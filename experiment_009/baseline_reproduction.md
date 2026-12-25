# Experiment 008 baseline reproduction

The existing saved output reports 40 controls and 40 positives for each of seven categories, with 40 calibration samples and a frozen threshold of 0.5 seconds. The metric counts were independently read from `experiment_008_results/metrics_report.md` and JSON; raw rows and counts agree.

| Scenario | TP | FP | TN | FN | Precision | Recall | Specificity | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| obvious behavior | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| subtle behavior | 0 | 0 | 40 | 40 | undefined | 0.0 | 1.0 | 0.0 |
| latency only | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| quality only | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| combined | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| provider error | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| timeout | 40 | 0 | 40 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |

The existing test suites were rerun during this mission; see the final response for actual counts. The benchmark's timeout path uses a loopback HTTP server with a 5 ms client timeout and delayed response, so it exercises a genuine socket timeout. The persisted ledger verifies and contains six pre-existing observations; the dashboard derives its status and chart values from that ledger.

Important qualification: the harness defines each positive as an exact fixed perturbation and each control as a repeated normal template. The scenario label is used to choose the synthetic input, as required for a controlled experiment, but cases within each cell are not independently sampled model responses. The stored `evaluation_ids_disjoint` flag is asserted by code rather than established via a separately materialized split. Therefore the set is a reproducible unit-level challenge, not an independent population benchmark. There is no evidence of prediction code reading labels, but calibration/evaluation separation is weaker than the report wording implies.
