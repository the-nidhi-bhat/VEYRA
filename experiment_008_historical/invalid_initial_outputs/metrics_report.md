# Experiment 008 synthetic benchmark

Threshold frozen before evaluation: 0.5000s. Synthetic results only; these do not establish generalization to real models or APIs.

| Scenario | N | TP | FP | TN | FN | Precision | Recall | Specificity | FAR | Mean delay (obs) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| normal | 30 | 0 | 0 | 30 | 0 | None | None | 1.0 | 0.0 | None |
| obvious_behavior | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| subtle_behavior | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| latency_only | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| quality_only | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| combined | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| provider_error | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |
| timeout | 30 | 30 | 0 | 0 | 0 | 1.0 | 1.0 | None | None | 15.5 |

Request cost is $0 because all cases are local synthetic evaluations. Undefined ratios and delays are recorded as null in JSON.
