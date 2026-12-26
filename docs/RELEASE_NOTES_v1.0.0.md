# VEYRA v1.0.0 — The Truth Behind Every Token

**Status:** proposed release notes; the tag and GitHub release have not been created.

VEYRA is an experimental Windows-compatible, local-first AI inference monitoring and evidence-verification project from Team Infinity ∞.

## Included

- Loopback dashboard for client-visible response behavior, latency, provider metadata, available quality probes, errors, and rule-based alerts.
- Local synthetic provider and seeded judge simulator with evaluator truth withheld until an explicit reveal.
- Authenticated local ledger and privacy-filtered Ed25519-signed evidence export.
- Standalone offline verifier using a separately supplied trusted public key and checkpoint; tampered-copy rejection workflow.
- PowerShell setup and launch scripts for Windows 10+ and Python 3.11+.
- Research protocols, preserved results, test evidence, security review, submission checklist, and short judge demo script.

## Verification recorded

- Fresh Python 3.11 dependency install succeeded with pinned `cryptography==51.0.1`; `pip check` was clean and `pip-audit` reported no known vulnerabilities.
- Fresh pytest completed with 139 passed, 2 intentional clean-checkout skips, and 22 subtests passed; security integration completed with 9 passed.
- Local startup, normal/degraded monitoring, signed export, independent verification, and tamper rejection passed.
- Bandit scanned 78 tracked Python files: 0 high, 13 medium, and 97 low findings. Residual findings remain documented; this is not a security certification.
- Gitleaks reported no findings in the scanned history.

## Research limits

Experiment 011 and Experiment 013 benchmark results are synthetic. Experiment 010 used two local quantizations from one small model family and found substantial misses and false alarms. Experiment 010B was post-hoc and near chance. No authenticated external-provider evaluation or representative production false-positive rate is established. Behavioral observations do not prove exact model identity, provider intent, or fraud.

## Installation and demo

From PowerShell at the repository root, run `.\setup.ps1` for development tests or `.\start_veyra.ps1` for the local demo. The default demo does not call an external provider and does not download models. See the [README](../README.md), [judge script](../submission/JUDGE_DEMO_SCRIPT.md), and [submission checklist](../submission/SUBMISSION_CHECKLIST.md).

## License status

VEYRA's original project source and documentation are offered under Apache License 2.0 in [`LICENSE`](../LICENSE). [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) records declared runtime/test dependency and historical model/runtime provenance. Third-party dependencies, model weights, provider services, and other upstream materials remain subject to their own terms; the project license does not grant rights to those materials. The proposed release tag has not been created.
