# Monitoring requirements matrix

| Threat | Client-visible signals | Controls and policy | Expected output | Limitation |
|---|---|---|---|---|
| Model A claimed, Model B served | Declared identity, provider-reported model/version, calibrated behavior reference | Compare metadata; keep behavioral rules as anomaly evidence only | `change evidence detected` for a metadata mismatch; otherwise `insufficient evidence` when behavior conflicts | Provider metadata may be inaccurate; behavior cannot prove identity |
| Silent version/config change | Reported version/configuration and observation time | Compare to explicit expected configuration; preserve provenance | Metadata-change evidence with the fields that differ | Unreported changes may be invisible or only behaviorally observable |
| Latency increase | Time to first token, total latency, prompt/task, provider/model/config, load/concurrency | Robust median/MAD baseline by matching probe/config; configurable session policy | Latency warning with measured values, baseline and threshold | Network, client load, and provider load are confounded |
| Throughput reduction | Output-token count, generation duration, tokens/second | Compare token throughput under matched task/config and load | Throughput warning with missing-data status | Token counts and timing boundaries may vary by adapter |
| Quality degradation | Deterministic reference-task score, format, refusal, missing/scoring status | Exact/local rules and fixed task suite; no LLM judge | Quality result by dimension and rule | Coverage is limited to tasks and references in the suite |
| Intermittent behavior | Per-request measurements, event order, session ID | Aggregate by independent session; require repeated or session-level evidence | Intermittent/session alert and first observed request index | Rare events can be missed; requests within a session are dependent |
| Rate-limit errors | HTTP status/error kind and count | Count explicit 429/rate-limit events separately from latency | Rate-limit event and session count | Does not establish why the limit occurred |
| Timeouts/failures | Timeout/error type, completed/missing responses, request latency | Preserve failed requests; do not score missing outputs as wrong answers | Timeout/failure alert; quality marked unevaluated | Client timeout and provider failure may be observationally similar |
| Probe evasion | Probe-task results, ordinary-traffic behavior flags | Separate deterministic reference probes from free-form traffic; label blind spots | `insufficient evidence` when probes pass but behavior evidence conflicts | A provider may recognize any predictable probe suite |

## Required observation fields

Every monitored event carries a stable event and session ID, UTC timestamp, provider and declared model/configuration, observed metadata when present, detector versions, measurement units, missing-data reasons, load/concurrency context when available, source label, evidence references, and explicit alert reasons. Simulator scenario labels stay in the evaluator and are not passed to detector logic.

## Output categories

- **Change evidence detected:** at least one client-visible provider-reported identity/version mismatch. This establishes a metadata discrepancy, not model identity or intentional substitution.
- **No change evidence detected:** identity metadata matches and calibrated behavior/reference signals remain in range with adequate calibration. This means the configured monitors found no discrepancy in the observed sample; it does not prove unchanged weights or routing.
- **Insufficient evidence:** metadata, calibration, response, or measurement coverage is missing/weak, or a behavior signal conflicts without identity evidence.
