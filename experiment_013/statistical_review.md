# Experiment 013 statistical review

## Evaluation design

The preregistered unit is one simulator session, not one request. The run used 240 normal calibration sessions and 1,320 held-out sessions, 120 for each of 11 scenarios. Each session contains eight requests, for 10,560 evaluation requests. Calibration seeds 13000–13239 do not overlap evaluation seeds. Four free-form prompt-suite variants each contribute 330 sessions; concurrency levels 1, 4 and 8 are balanced. The seven exact-reference prompts are fixed across sessions. The inference is conditional on this local generator, its prompt-suite mix, and one shared frozen calibration fit.

## Primary signal comparison on the new held-out sessions

| Target signal and detector | TP | FP | TN | FN | Precision | Recall | Specificity | Cross-scenario FPR (Wilson 95%) | Median / p90 delay |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Broad latency shift, Experiment 011 rules | 240 | 44 | 1,036 | 0 | 84.5% [79.8, 88.3] | 100% [98.4, 100] | 95.9% | 4.07% [3.05, 5.42] | 8 / 8 requests |
| Broad latency shift, matched Experiment 013 | 240 | 22 | 1,058 | 0 | 91.6% [87.6, 94.4] | 100% [98.4, 100] | 98.0% | 2.04% [1.35, 3.07] | 4 / 4 requests |
| Broad latency shift, fixed session median >1 s | 0 | 0 | 1,080 | 240 | undefined | 0% [0, 1.58] | 100% | 0% [0, 0.35] | not detected |
| Intermittent slowdown, Experiment 011 rules | 45 | 189 | 1,042 | 44 | 19.2% [14.7, 24.8] | 50.6% [40.4, 60.7] | 84.6% | 15.35% [13.45, 17.47] | 6 / 8 requests |
| Intermittent slowdown, matched Experiment 013 | 67 | 0 | 1,231 | 22 | 100% [94.6, 100] | 75.3% [65.4, 83.1] | 100% | 0% [0, 0.311] | 5 / 8 requests |
| Intermittent slowdown, fixed two requests >1 s | 0 | 56 | 1,175 | 89 | 0% [0, 6.4] | 0% [0, 4.1] | 95.5% | 4.55% [3.52, 5.86] | not detected |

Brackets show Wilson 95% intervals over session counts. For the two primary comparisons, the positive sets contain 240 broad-shift sessions and 89 sessions with at least two realized intermittent slow requests. The remaining sessions form each signal's negative set. FPR intervals do not include calibration-estimation uncertainty or uncertainty about simulator design. The fixed threshold baselines are intentionally simple and do not fit the data.

The matched broad-latency rule halved cross-scenario false positives versus the unchanged Experiment 011 implementation on the same Experiment 013 sessions (22 versus 44), while both detected 240/240 broad-shift cases. The matched intermittent rule detected 67/89 positive sessions and had 0/1,231 cross-signal false alarms. Zero observed false alarms still has a Wilson upper endpoint of 0.311% in this specific sample. It does not establish a production false-positive rate.

## Original Experiment 011 results remain intact

Experiment 011 reported 100/100 latency recall and 152/900 cross-scenario false positives (16.9%). For intermittent slowdown it reported 40/97 recall (41.2%) and 3/1,003 false positives (0.3%). Those historical files are byte-hash checked by the Experiment 013 runner and were not edited. The new same-session comparison uses different scenario strengths, prompt variation, concurrency, and seeds. Its Experiment 011-rule results are a controlled comparison on the new generator, not a replacement or direct replication of the original rates.

On the new mix, Experiment 011 latency false alarms all came from intermittent-slowdown sessions (44/120). Its intermittent-slowdown false alarms came mostly from throughput-reduction sessions (114/120), plus several other scenario groups. That fits the confounding mechanism: total latency combines first-token delay and generation duration, so slower token generation can resemble broad latency inflation; the former request-count rule also reacts to ordinary session-level variation and to sparse slow requests. The matched detector separates TTFB from token-normalized generation throughput and matches calibration by task and concurrency.

## Secondary signals and an inconclusive category

- Matched throughput reduction: TP 240, FP 3, TN 1,077, FN 0. Precision 98.8%, recall 100%, specificity 99.7%, FPR 0.28% [Wilson 95%: 0.09, 0.81], median/p90 delay 4/4 requests. The fixed 20 tokens/second baseline detected 43/240 (17.9%) with no false alarms in this generator.
- Provider-reported metadata discrepancy: 347/347 sessions with an injected reported mismatch were flagged, with 0/973 other sessions flagged. This tests a visible metadata field, not model identity.
- Local reference quality: 240/240 injected quality-degradation sessions were flagged, with 0/1,080 negatives. This deterministic scorer does not represent broad semantic quality.
- Rate-limit and timeout signals each detected 120/120 explicitly injected sessions and had 0/1,200 cross-scenario false alarms. Their Wilson FPR upper endpoint is about 0.32% under this sample.
- Probe coverage: the 120 injected missing-probe sessions were flagged, but 248/1,200 sessions without the injected probe-evasion scenario also had missing probes. All 248 false positives came from the rate-limit and timeout scenarios. This is a coverage measurement, not detection of intent to evade.

Metrics with a zero denominator are null/undefined in JSON and blank in the CSV where applicable. Request counts remain nested observations and do not inflate session sample sizes.

## Resource measurements

The final benchmark run took about 10 seconds and recorded approximately 27.3 MB of Python-traced peak allocations. It made zero external provider calls, generated zero real-model responses, and incurred zero paid API cost. These measurements are from the execution environment and are not a throughput or deployment estimate.

## Statistical limitations

The simulator's attack strengths and normal distribution are authored, known, and discrete. There is one fixed calibration set shared across evaluation sessions. The four free-form prompt suites and three concurrency strata improve coverage but do not represent provider workloads. Wilson intervals treat sessions as independent conditional on the generator and fitted calibration. They do not quantify prompt population, calibration, model, provider, or temporal drift uncertainty. No real-provider validation was performed.
