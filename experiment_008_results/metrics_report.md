# Experiment 008 balanced synthetic evaluation

Calibration n=40; held-out evaluation threshold frozen at 0.5000s. Each scenario: 40 controls + 40 positive cases. Synthetic only.

| Scenario | N | TP | FP | TN | FN | Precision | Recall | Specificity | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| behavior_obvious | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| behavior_subtle | 80 | 0 | 0 | 40 | 40 | None | 0.0 | 1.0 | 0.0 |
| latency_only | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| quality_only | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| combined | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| provider_error | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| timeout | 80 | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
