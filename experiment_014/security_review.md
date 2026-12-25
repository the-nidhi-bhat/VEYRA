# Experiment 014 security review

**Scope:** source review and automated tests of the local application integration on Windows 10 / Python 3.11.9. This is a bounded review, not a penetration test or security certification.

## Controls implemented and exercised

- **Network exposure:** server creation rejects non-loopback bind addresses. Routes require a loopback `Host`; POST routes also require same-origin requests. Default mode does not create an external provider adapter. Live HTTP checks returned 200 for `/`, `/static/app.css`, `/static/app.js`, and `/api/status`; response security headers included a same-origin CSP.
- **Input bounds:** JSON bodies require exactly one valid `Content-Length`, are limited to 8,192 bytes, reject transfer encoding and non-finite numbers, and require object JSON. Provider prompts and model labels have application bounds. Oversized body and foreign Origin cases returned 400 and 403 in automated tests.
- **Artifact access:** artifacts are resolved through in-memory generated-ID maps and a fixed filename allowlist. Traversal-shaped paths return 404. Private keys and raw ledger paths are never returned from routes.
- **Browser injection:** static JavaScript renders dynamic values with DOM nodes and `textContent`; no data is inserted with `innerHTML`. CSP disallows inline scripts, remote scripts, objects, and framing.
- **Ledger integrity:** app status reads only a verified ledger snapshot. On verification failure it withholds record rows and marks the ledger unverified. Existing ledger writes use process/thread locking, atomic replacement, and symlink checks. Concurrent write and tampering regression tests passed.
- **Signed evidence:** export is produced only after local source-ledger verification, contains filtered public records, and is independently verified before the app reports success. The ephemeral Ed25519 private key stays in process memory. The changed-copy test rejects the altered bundle while the original still verifies.
- **Provider errors and secrets:** HTTP adapter errors are classified and sanitized; response bodies are not included in error messages. API credentials are read from a named process environment variable and do not enter source files or logs. External access requires startup opt-in and an explicit UI confirmation per request/calibration.
- **Concurrency and shutdown:** ledger process/thread locks are covered by regression tests. The PowerShell launcher was run, its HTTP routes were exercised, and Ctrl+C completed shutdown without an observed orphan server.

## Known limits and unresolved checks

- The signing key is ephemeral and is not a production key-management design. A local privileged attacker can alter local process/files. Independent checkpoint custody remains necessary to detect rollback or a compromised signing key.
- Loopback binding and same-origin protections reduce exposure; local malware, browser extensions, DNS rebinding variants, and operating-system compromise are outside this test scope.
- The application has no authentication because its supported mode is a user-operated local demo. Do not expose it through a reverse proxy or network interface.
- No authenticated external provider was configured or called. External network behavior, provider-specific SSE variants, and provider account billing were not tested.
- No dependency vulnerability database scan was completed in this environment. The pinned runtime dependency is `cryptography==51.0.1`; the official project changelog and PyPI release metadata were checked. PyPI indicates Trusted Publishing for this release, but package provenance does not replace an advisory scan or local installation verification. See [official changelog](https://cryptography.io/en/stable/changelog/) and [PyPI release metadata](https://pypi.org/project/cryptography/51.0.1/).
- Fresh venv and bundled `ensurepip` succeeded, but pinned dependency installation failed because `PIP_NO_INDEX=1`, no wheel is cached, and the configured `HTTP_PROXY` / `HTTPS_PROXY` point at unavailable `127.0.0.1:9`. No environment setting was changed. The existing ignored project venv contains the pinned dependency. A clean network-enabled install remains unverified.

## Test evidence

- Full repository regression: 142 passed, 8 subtests passed.
- Security integration: 9 passed.
- New application tests cover content headers, Host/Origin restrictions, request size limits, artifact traversal, prompt-term redaction, ledger failure withholding, demo ground-truth separation, signed export verification, and tampered-copy rejection.
- Gitleaks staged scans reported no leaks for the Experiment 014 code commits. Sensitive local evidence/key files were not staged.

These results support the listed tested behavior only. They do not establish absence of vulnerabilities.
