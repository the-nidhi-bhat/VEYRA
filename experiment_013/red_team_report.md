# Experiment 013 red-team report

## Exercised scenarios

The frozen evaluation generated 120 independent sessions in each scenario: honest provider, full metadata substitution, intermittent metadata substitution, broad latency inflation, intermittent slowdown, throughput reduction, rate limiting, timeouts, quality degradation, mixed attack, and probe evasion. Evaluator truth remained separate from the `Observation` objects and detector return values. The raw JSON/CSV rows preserve the true label and the observations separately.

## Findings

- Matched task/concurrency TTFB checks reduced latency cross-scenario false positives from 44 to 22 on the same holdout and reduced the session decision delay from 8 to 4 requests. The 22 remaining false positives came from intermittent slowdown. They are still latency evidence, not proof of an attack.
- The matched intermittent rule detected 67 of 89 sessions with at least two realized slow requests. It missed 22. The fixed two-requests-over-one-second baseline detected none and generated 56 false positives. No threshold was tuned after opening the holdout.
- The unchanged Experiment 011 intermittent rule produced 189 false positives, including 114 in the throughput-reduction scenario. Total latency confounded slower generation with response delay.
- Three matched throughput false positives occurred across intermittent substitution and broad latency inflation. Token normalization reduces the confound but does not eliminate it.
- Missing probe coverage was observed in every rate-limit and timeout session. The detector correctly reports incomplete evidence; it cannot determine whether missing output reflects intentional probe evasion or ordinary service failure.
- Metadata substitutions were detected from the provider-reported fields. A provider that lies consistently or omits metadata is outside identity verification capability.

## Reliability and failure tests

Automated tests exercise corrupt/malformed observations, insufficient telemetry and explicit inconclusive results, concurrent read-only detector evaluations, simulated ledger write failure, process exit immediately before atomic file replacement, invalid/untrusted signing keys through Experiment 012 tests, failed exports, altered bundle records, untrusted checkpoints, and loopback-only HTTP behavior. The signed-bundle integration checks that raw response text and private key material are absent from the exported bundle. The local dashboard does not serve the private HMAC ledger.

The process-interruption test demonstrates preservation of the previous target file when interruption occurs before atomic replacement. It does not prove crash consistency across every filesystem, power-loss mode, or antivirus/backup product. Threaded detector tests do not test a real provider's concurrent request semantics.

## Invalid benchmark report attempts

Four report-generation attempts remain under `failures/attempt_001` through `attempt_004`. They retain the original raw outputs and must not be treated as valid results:

1. `attempt_001` summary looked up the internal probe-coverage signal under the public metric name and counted true observations as misses.
2. `attempt_002` corrected the mapping but labeled missing-probe coverage as probe-evasion detection, implying intent the detector cannot observe.
3. `attempt_003` corrected that signal label but had tiny floating-point artifacts at zero in Wilson interval lower endpoints.
4. `attempt_004` had valid metric labels and intervals but omitted the exact calibration profiles and source hashes needed for full reproducibility.

The final benchmark runner fixes these reporting defects, refuses to overwrite outputs, and records the actual calibration profiles and source hashes. The decision rules and held-out seeds were not changed in these report corrections.

## Security and claims

Signed evidence uses the Experiment 012 Ed25519 format. The judge demo generates an ephemeral in-memory signing key, writes only its public key and signed checkpoint to the local ignored output folder, and invokes the standalone verifier. The simulated HMAC ledger remains local. The evidence signature binds sanitized observations and detector outputs. It does not authenticate the truth of provider metadata, evaluator labels, or scenario intent.
