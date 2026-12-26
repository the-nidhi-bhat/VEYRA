# Experiment 014 handoff

Experiment 013 demonstrates that matched task/concurrency TTFB rules reduced false alarms in a local synthetic simulator and improved intermittent-slowdown sensitivity relative to the unchanged Experiment 011 rules on newly generated sessions. It also exposes residual misses, false alarms, and ambiguity between missing probes and intentional evasion. It does not establish real-provider operating characteristics.

Recommended prerequisites for any future milestone:

1. Obtain an explicitly authorized staging provider or representative trace set with a privacy/retention plan and a fixed cost ceiling.
2. Predefine independent provider, time, prompt and load strata. Include at least 300 independent same-provider negative sessions if the intended false-positive bound requires that scale, and account for calibration uncertainty.
3. Keep provider identity, latency, throughput, rate-limit, timeout and quality outcomes separate. Do not treat provider-reported model labels as identity attestation.
4. Validate token accounting against each adapter's actual streaming semantics and test queueing, concurrency, retries and network jitter under controlled conditions.
5. Validate quality references with independent human review and separate missingness from incorrect answers.
6. Red-team the judge server and evidence export under a documented threat model before considering broader use.
7. Freeze one primary detector and one threshold set before collecting the confirmatory holdout. Report failures and all session rows.

**Readiness:** Experiment 014 is not started. A real-provider validation study is a prerequisite before making claims about production false-positive rates or service integrity. No new model download or external provider call is authorized by this handoff.
