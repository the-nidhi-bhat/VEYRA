# Experiment 014 — product integration

Experiment 014 integrates VEYRA's existing monitoring, local judge simulator, and independently verifiable evidence into one reproducible Windows application. It preserves the research modules and historical results. Synthetic simulator outcomes, local adapter checks, and any future external-provider measurements are reported separately.

The integration audit and prioritized release plan are in [`integration_audit.md`](integration_audit.md) and [`release_plan.md`](release_plan.md). Security, measured performance, regression results, installation status, demo instructions, and limitations are recorded in the linked reports below.

## Trust and scope

- The default app binds to loopback and uses the local synthetic provider/demo.
- A provider-reported model/version is a claim, not cryptographic identity.
- Experiment 013 thresholds require matched calibration and remain experimental. They are not silently applied to external providers.
- Signed export authenticates a sanitized bundle under a supplied trusted key. It does not prove observation truth, completeness, or provider fraud.
- No paid service, model download, external endpoint, deployment, or evidence upload is part of this work.

## Reports

- [Security review](security_review.md)
- [Performance results and raw measurements](performance_results.md) · [`performance_measurement.json`](performance_measurement.json) · [`measure_local.py`](measure_local.py)
- [Validation results](validation_results.md)
- [Installation verification](installation_verification.md)
- [Judge demo runbook](judge_demo_runbook.md)
- [Limitations](limitations.md)
- [Final release report](final_release_report.md)
