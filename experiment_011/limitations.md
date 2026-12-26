# Experiment 011 limitations

- All benchmark scenarios are deterministic local simulation. There are no external provider calls, model generations, real service measurements, or paid API costs.
- Reported model changes are simulator-controlled provider metadata differences. This cannot prove the underlying model changed; metadata can be false or unavailable.
- Behavior statistics can vary naturally with prompts, sampling, model versions, and session composition. Behavior-only deviations are explicitly insufficient evidence for identity.
- The seven-task suite is narrow, mostly simple, exact-match work. It does not measure broad reasoning, calibration, safety, multilingual capability, or semantic equivalence.
- One fixed prompt suite and scenario generator cannot represent prompt population, provider infrastructure, concurrency, regional variation, or adversarial adaptation. Wilson intervals quantify session sampling within this generator only.
- The fixed 50-session calibration set and robust median/MAD thresholds are not service-level objectives and have no deployment validation.
- The local authenticated ledger and adjacent anchor are not independently trusted against a privileged local attacker. The dashboard reports the verification result from this existing mechanism; it does not strengthen it.
- Python `tracemalloc` is not process RSS or system-wide memory. Runtime numbers describe simulator and monitor execution on the machine that ran them.
- The benchmark's cost is zero only because no external service or model is used; this is not a cost estimate for live monitoring.
- No production-grade false-positive rate, exact model identification, fraud detection, or security certification is established.
