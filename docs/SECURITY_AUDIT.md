# VEYRA security audit

**Assessment date:** 2026-12-25

**Scope:** Experiment 014 integrated local application, evidence ledger and signed export/verifier paths, provider adapter, research utilities, tests, configuration, and tracked Python source.
**Verdict:** Conditional pass for local experimental use. This review is not a security certification or production deployment approval.

## System and threat model

VEYRA is a local experimental AI inference integrity monitor. The app is intended to bind only to loopback. It can call an external provider only when an operator supplies an endpoint and explicitly confirms the request. Its evidence format authenticates records and signed bundles; it cannot prove provider truth, completeness, intent, or exact model identity from behavioral observations.

Considered inputs include local HTTP requests, provider responses, ledger and bundle files, command-line paths, and simulator/evaluation data. Relevant threats include a malicious local webpage or process, malformed or tampered evidence, accidental secret disclosure, unsafe endpoint redirection, and resource exhaustion. The local user account, Python/runtime installation, Git executable, and machine administrator are trusted. The app has no authentication boundary between local OS users; loopback binding is exposure reduction, not user authentication.

## Confirmed issue remediated

### Experiment 010 local inference HTTP boundary — Medium before fix, mitigated

`experiment_010.run_experiment.post()` had one caller, `infer()`, which constructed an HTTP URL from a local fixed host and runner port. The health URL was also assembled from the runner port. No config, environment, CLI, or provider input could set either URL. This meant the exercised path was loopback-only, so the original B310 finding was not evidence of an exploitable remote request path in the checked-in runner.

The helper nevertheless accepted an arbitrary URL and used `urllib.request.urlopen`, which permits schemes beyond HTTP and follows redirects. It had no local-only invariant. The runner now accepts only plain HTTP to `127.0.0.1`, an explicit valid port, and the exact expected path, with no credentials, query, or fragment. `http.client.HTTPConnection` is used directly and does not follow redirects. The health check has a separately validated port and fixed `/health` path. Payloads, generation parameters, and timeout values are unchanged. No benchmark result, threshold, or experiment conclusion was edited.

Regression coverage uses a local test server to prove allowed requests, rejection before connect for invalid targets, refusal to follow redirects, and invalid port handling. Five new tests passed.

## Application and evidence review

- **Network exposure:** `veyra_app.create_server()` accepts only `127.0.0.1`, `localhost`, or `::1`. The judge demo similarly refuses non-loopback bind addresses. The main app checks a loopback Host and requires same-origin POSTs. A local process can still connect; there is no OS-user authentication.
- **HTTP parsing and resource limits:** JSON POSTs require exactly one numeric `Content-Length`, reject transfer encoding, require `application/json`, cap bodies at 8,192 bytes, reject non-finite JSON constants, and close denied requests. Python's threaded server has no global concurrency cap, so a hostile local process can still consume threads or CPU; there is no remote-network exposure by default.
- **Routing and files:** application routes are explicit. Artifact IDs must exist in in-memory maps and filenames are selected from a fixed allowlist. Static files are fixed paths and symlinks are refused. Bundle verification requires the exact expected file set, rejects symlinks/non-files, and caps individual files at 128 MiB (README at 1 MiB). This is not a general-purpose archive extractor.
- **Provider HTTP:** the adapter requires explicit approval, validates HTTP(S) URLs and embedded credentials, bounds request/response sizes, sanitizes errors, and refuses redirects. An explicitly approved public endpoint can still resolve to an unexpected address or change DNS; the adapter is a user-configured client and does not implement a comprehensive DNS-rebinding defense. Operators should use trusted endpoints.
- **Ledger/key handling:** local HMAC key material is generated with `secrets`, written through a temporary file with restrictive mode intent, and ledger updates are locked and atomically replaced. Symlink paths are rejected at initialization; snapshots verify the chain and anchor before returning. On Windows, `chmod(0600)` does not itself establish a restrictive DACL, so confidentiality ultimately depends on the directory ACL and account boundary. The local anchor and key are not independent against a machine administrator or an attacker able to replace both.
- **Signed export/verification:** canonical JSON disallows duplicate keys, noncanonical forms, unsupported numeric values, and malformed records. Chain order, unique record IDs, record hashes, Ed25519 signatures, a separately trusted public key, and signed checkpoint contents are checked. External checkpoint matching detects a mismatch with the supplied checkpoint; without an independently obtained checkpoint, rollback/freshness is not established. Signature verification proves integrity under the trusted key, not provider truth or misconduct.
- **Tampering and malformed evidence:** existing tests exercise altered payloads, invalid HMAC, deletion, reorder, replacement, truncation, wrong keys, checkpoint corruption, malformed/missing files, and refusal to append after ledger tampering. These tests passed in this run. A compromised signing key can create apparently valid new evidence; key custody remains an operational dependency.
- **UI injection and disclosure:** the production dashboard builds DOM text with `textContent`/text nodes, and response previews are rendered as text. Raw prompts/responses are not included in portable evidence bundles. The judge demo deliberately displays ground truth only after the operator presses its explicit reveal control; ground truth is kept out of the detector input. The demo page uses escaping before rendering generated values as HTML.
- **Subprocesses/deserialization:** reviewed subprocess calls use argument arrays, no shell, local interpreter/script paths or fixed Git commands, and no attacker-controlled shell string. The Experiment 014 manifest invokes `git` by name, so a hostile executable earlier on `PATH` is a developer-environment risk. No unsafe pickle or YAML object deserialization was found in tracked application code.
- **Dependencies/configuration:** runtime dependencies are pinned in `requirements.txt`; test tools are pinned separately. `pip check` passed. A fresh vulnerability-service query was blocked by the sandbox's configured proxy at `127.0.0.1:9`; no current vulnerability result is claimed. No additional dependency was introduced.

## Bandit review

The earlier 4,748-line scan was incomplete for this repository: it covered a subset of Experiments 009–014 and did not include root application modules. The supplied `bandit-review.json` is an existing untracked user file and was not changed. Its visible metadata had only two medium `results` entries; it did not preserve the reported 27 low findings individually. A fresh scan is recorded in `SECURITY_TEST_RESULTS.md`.

Both original Experiment 010 B310 sites were traced. The `post()` caller was `infer()` and supplied a fixed loopback URL; health probing used the fixed loopback runner port. The unsafe generic-helper/redirect behavior was still narrowed as described above. Remaining B310 findings are in Experiment 008's controlled local timeout fixture and tests using local servers; their URLs are fixture-owned loopback values, not production-controlled URLs.

The fresh full-source scan has 89 low findings, reviewed by finding class and callsite:

| Bandit class | Count | Review |
|---|---:|---|
| B311 pseudo-random | 5 | Seeded simulators and bootstrap/resampling code; randomness is for reproducibility, not secrets or authentication. |
| B404/B603 subprocess | 21 | Local verifier/demo/test invocations and fixed Git metadata commands use argument arrays without a shell. No shell-injection path found. |
| B607 partial executable path | 7 | `git` is resolved from the developer `PATH` by the local release-manifest utility. Retained as a trusted-workstation assumption. |
| B105 hardcoded password | 10 | One temporary passphrase protects an ephemeral adversarial-test key in a temporary directory; the rest are measurement values, probe text, or deliberate secret-redaction test sentinels. None are production credentials. |
| B405 XML parser import | 2 | Standard ElementTree imports in the pitch generator and its test; generator serializes its own XML and does not parse an attacker-supplied deck. The test parses the checked-in/generated fixture. |
| B101 assertions | 44 | Pytest application tests use assertions as test checks; these are not production authorization or validation controls. |

The individual low-finding locations were also checked: B311 occurs in `experiment_008.py`, `experiment_010/postprocess_results.py`, `experiment_010b/detector_diagnostics.py`, and the Experiment 011 and 013 simulators. B404/B603 cover the Experiment 010 local llama-server launch, Experiment 012/013 standalone verifier demos, the Experiment 014 local Git-manifest helper, and three tests that launch local scripts. B607 is limited to the seven fixed Git commands in `experiment_014/build_release_manifest.py`. B105 occurs in `experiment_012/adversarial_runner.py` (temporary fixture passphrase), `tests/e012_fixtures.py`, `tests/test_alert_engine.py`, `tests/test_experiment_012_exporter.py`, `tests/test_experiment_012_format.py`, `tests/test_provider_adapter.py` (redaction sentinels), and `tests/test_quality_monitor.py` (probe text). B405 is the ElementTree import in `submission/build_pitch.py` and its pitch test. All 44 B101 results are in `tests/test_veyra_app.py` and are pytest assertions.

The medium findings in the fresh scan are 9 B310 (one controlled Experiment 008 loopback timeout fixture and eight local test requests), one B104 deliberate bind-to-non-loopback negative test, and three B314 parses of the repository's checked-in/generated pitch XML in tests. No medium finding was identified in the production application paths by this scan. These remain visible and were not suppressed.

## Remaining limitations and release conditions

1. Keep the app local-only unless authentication, CSRF protection, concurrency limits, and a deployment threat model are added and independently reviewed.
2. Obtain a successful dependency vulnerability audit through an authorized network path before release packaging; `pip check` is not a vulnerability scan.
3. Protect ledger/key directories with Windows ACLs and distribute trusted public keys/checkpoints independently of the evidence bundle.
4. Treat all detector signals as evidence for review, not proof of provider fraud or exact model identity.
5. The audit is code/test based and does not include penetration testing, a formal cryptographic review, or a full Windows ACL deployment assessment.
