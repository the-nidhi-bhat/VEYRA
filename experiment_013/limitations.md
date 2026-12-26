# Experiment 013 limitations

- Every benchmark result is synthetic. No external inference provider or real model was evaluated.
- The scenarios, distributions, normal-performance variation and attack strengths are implemented by the project. They cannot stand in for unknown real provider workloads.
- Each session has eight nested requests. The held-out sample has 1,320 sessions but only four free-form prompt variants; the exact-reference probes remain fixed.
- The 240-session calibration set is shared across all held-out evaluation sessions. Confidence intervals are conditional on that fitted set and omit calibration uncertainty.
- Cross-scenario FPR depends on the explicit scenario mixture. The balanced Experiment 013 mix differs from Experiment 011's original mix, so original and new rates are preserved separately.
- Matched TTFB rules still produce 22/1,080 false positives for broad latency shift. Intermittent slowdown recall is 67/89, leaving 22 misses.
- Throughput can still be affected by token-count error, streaming semantics, batching, queueing, prompt size, cache state and concurrency behavior not represented fully here.
- A missing quality probe can result from an outage, refusal, malformed response, adapter error or deliberate evasion. VEYRA cannot infer intent from absence alone.
- Metadata checks inspect provider-reported fields. They do not provide cryptographic model attestation.
- Exact-reference quality checks cover a small deterministic local task set. They do not measure general semantic quality or safety.
- Signed evidence verifies the exported record chain under a trusted key. It does not establish observation truth, completeness before export, correct detector logic, or provider misconduct.
- The demo's local HMAC ledger and demo signing materials are not production key custody. The signer key is ephemeral and no external timestamp or checkpoint custodian is used.
- The dashboard binds to loopback only and uses the standard-library HTTP server. It is a judge demo, not hardened multi-user software.
- Reliability tests cover selected failure injections. They do not establish cross-platform durability, process safety under all power-loss modes, or performance under real concurrent network requests.
- Zero observed false positives is not a zero production rate. For example, 0/1,231 has a Wilson upper endpoint around 0.31% before accounting for calibration, prompt, provider, or temporal variation.
