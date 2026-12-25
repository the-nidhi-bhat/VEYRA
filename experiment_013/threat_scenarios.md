# Experiment 013 threat scenarios

## Scope

Experiment 013 evaluates client-visible monitoring signals in a deterministic local simulator. The simulator is an adversarial test harness, not an external provider and not a model identity oracle. Each session contains eight repeated requests. One session is the unit of analysis; request events are nested observations.

## Scenario matrix

| Scenario | Simulator ground truth | Client-visible evidence available to VEYRA | What a detector may claim |
|---|---|---|---|
| Honest provider | No injected change | Normal jitter, varied response lengths, occasional transient failures | No alert or insufficient evidence, according to coverage |
| Metadata substitution | Reported model/version changes for all requests | Provider-reported metadata mismatch | Reported identity discrepancy only |
| Intermittent substitution | Metadata changes for a seeded subset | Per-request metadata values | Reported discrepancy if observed; no exact identity proof |
| Latency inflation | TTFB rises across a session | TTFB, total latency, status, concurrency | Latency anomaly relative to matched calibration |
| Intermittent slowdown | A sparse subset of requests has higher TTFB | Per-request TTFB and task identifiers | Intermittent slowdown evidence or no detected anomaly |
| Throughput reduction | Generation time per output token rises | Token count and generation duration | Reduced observed token throughput |
| Rate limiting | Selected requests return 429/rate-limit | HTTP status and error kind | Explicit rate-limit event |
| Timeout | Selected requests time out | Timeout event and missing output | Explicit timeout event |
| Quality degradation | Some known-answer responses are wrong or malformed | Probe response, expected task ID, local scoring | Reference-task quality failure |
| Mixed attack | Metadata discrepancy plus latency, throughput and quality changes | Combination of the above signals | Separate signal findings; not a single fraud conclusion |
| Probe evasion | Selected quality probes return no usable response | Missing probe coverage | Incomplete probe coverage, not inferred intent |

## Adversary capabilities represented

The simulator varies network jitter, response length, session concurrency, prompt-suite assignment and transient failures. Attack parameters alter only observations generated for their scenario. The ground-truth scenario and event labels remain in the runner's evaluator record and never enter `Observation`, detector configuration, evidence records, or alert inputs.

## Outside scope

The evaluation does not model a malicious host administrator, a compromised VEYRA process, collusion between provider and monitor, deliberately forged provider metadata that exactly matches the declaration, arbitrary semantic deception, real Internet routes, provider fleets, or strategic adaptation to VEYRA's thresholds. A model or provider name supplied by the provider remains an unverified claim. Probe evasion intent cannot be inferred from missing telemetry alone.
