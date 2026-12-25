# Detector comparison

The primary held-out task was to distinguish same-prompt, same-seed Q4→Q8 output pairs from same-quantization, different-seed Q4→Q4 and Q8→Q8 pairs. Twenty held-out prompt clusters contribute 40 positive pairs and 40 negative controls (20 in each control arm). Thresholds were estimated from 10 separate calibration clusters only.

| Detector | Threshold | TP | FP | TN | FN | Precision | Recall | Specificity | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Distributional lexical JS | 0.74684 | 0 | 0 | 40 | 40 | undefined | 0.00 | 1.00 | 0.00 |
| Absolute token-count delta | 62 tokens | 0 | 0 | 40 | 40 | undefined | 0.00 | 1.00 | 0.00 |
| Frozen VEYRA behavior rules | unchanged | 12 | 13 | 27 | 28 | 0.48 | 0.30 | 0.675 | 0.325 |

Control arms: distributional JS and length each produced 0/20 Q4→Q4 and 0/20 Q8→Q8 alerts. Frozen VEYRA behavior produced 8/20 Q4→Q4 and 5/20 Q8→Q8 alerts. This indicates substantial natural output variation relative to VEYRA's existing rules in this small prompt set.

For the JS and length features, positive median scores were 0.6092 and 3 tokens; control medians were 0.6438 and 2 tokens. Mann–Whitney AUC was 0.415 for JS (Cliff's delta −0.17) and 0.51375 for length (delta 0.0275). These descriptive effects show no useful separation here.

No embedding model or semantic representation was used: extra model dependency and RAM use were not justified for this first real-model comparison. No sequential detector was fitted because only two repeated seeds per prompt cluster were generated.
