# VEYRA submission checklist

**Project:** VEYRA — The Truth Behind Every Token

**Team:** Team Infinity ∞

**Competition:** India AI Fest 2027 · PS7 — Verify What You Pay For

## Verified project materials

- [x] README setup, monitoring workflow, evidence verification, security boundaries, and research links checked; all local links resolve.
- [x] Project summary, architecture, evaluation summary, limitations, release verification, and judge runbook are present.
- [x] Python 3.11 fresh installation, application smoke test, signed export, independent verification, and tamper rejection were exercised.
- [x] Synthetic results and local-model results are distinguished; no production-provider validation or exact-model identity claim is made.
- [x] Final-release PR is open against `main`; individual commits are preserved.

## Required owner/organizer decisions

- [ ] Fill the pitch deck’s `[Verified team member names]`, `[Institution]`, and `[Contact]` placeholders with confirmed information. The deck was inspected but intentionally not edited.
- [x] Review the project's Apache-2.0 `LICENSE` and `THIRD_PARTY_NOTICES.md`; keep third-party dependency and model materials under their respective upstream terms.
- [ ] Confirm the project contributors are authorized to license the original project source and documentation under Apache-2.0; no copyright owner or contributor list has been inferred.
- [ ] Check the competition portal’s required formats, team details, and submission deadline directly before uploading.
- [ ] Obtain human review and explicit approval before merging PR #1 or creating/publishing the proposed `v1.0.0` tag.

## Judge demo preflight

- [ ] Use Windows 10 or later, PowerShell, Python 3.11+, and a working install source for the pinned dependency if it is not already installed.
- [ ] Start with `.\start_veyra.ps1`; keep the demo on loopback and leave external-provider mode disabled.
- [ ] Use the exact known-answer probe in `JUDGE_DEMO_SCRIPT.md` for evaluated normal/degraded quality results.
- [ ] Export a signed bundle, verify it independently, and demonstrate rejection of an altered copy.
- [ ] Explain that simulator truth is revealed after detector output and that rule alerts do not prove model identity or provider misconduct.
- [ ] Stop the app with Ctrl+C; do not upload local evidence ledger, HMAC key, or anchor.

## Artifacts and claims

- [ ] Use the unchanged three-slide pitch deck only after replacing its placeholders. Its synthetic benchmark figures were checked against Experiment 013 results.
- [ ] Describe the 13 medium and 97 low Bandit findings with their documented dispositions; do not call VEYRA security-certified.
- [ ] Do not claim a production false-positive rate, provider fraud finding, or external-provider benchmark.
- [ ] Keep the four untracked Experiment 011 failure outputs private to the working directory unless separately reviewed for release.
