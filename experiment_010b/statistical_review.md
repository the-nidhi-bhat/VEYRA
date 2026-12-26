# Statistical review

## Analysis set and dependence

The held-out set contains 40 Q4→Q8 positive comparisons and 40 negative controls (20 Q4→Q4, 20 Q8→Q8) across **20 prompt clusters**. There are two positive seed comparisons per prompt, but they share the prompt. Each prompt also contributes both negative-control arms. The 80 rows are not 80 independent sessions. All bootstrap intervals below resample the 20 prompt clusters, preserving every row in a sampled cluster. They are percentile intervals from 5,000 resamples with seed 101010. Per-comparison Wilson intervals are secondary and assume more independence than the design provides.

The classes are balanced by design. Sample precision and average precision do not estimate a deployment prevalence. Thresholds in the table are calculated from the separate 10-cluster calibration set, except the VEYRA detector, whose rule remains frozen as originally implemented.

## Existing detectors, independently recomputed

| Signal | Calibration threshold | TP | FP | TN | FN | Precision | Recall | FPR | ROC AUC (cluster bootstrap 95%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Token-distribution JS | 0.746840 | 0 | 0 | 40 | 40 | undefined | 0.000 | 0.000 | 0.415 [0.312, 0.518] |
| Token-count delta | 62 tokens | 0 | 0 | 40 | 40 | undefined | 0.000 | 0.000 | 0.514 [0.424, 0.596] |
| Frozen VEYRA behavior flag | unchanged Boolean rule | 12 | 13 | 27 | 28 | 0.480 | 0.300 | 0.325 | 0.488 [0.463, 0.500] |

The JS positive median was 0.6082 versus 0.6397 for controls. Token-count-delta medians were 2.5 versus 2 tokens. Their score distributions overlap heavily. The JS AUC below 0.5 is descriptive; reversing direction after seeing the evaluation would be post hoc and does not rescue the detector. Thresholds explain the zero alerts: the calibration 95th-percentile operating points were conservative, and neither feature crossed its threshold in the held-out set.

The frozen behavioral rule alerted on 8/20 Q4→Q4 controls and 5/20 Q8→Q8 controls. Its comparison-level Wilson 95% intervals are [0.181, 0.454] for recall and [0.201, 0.480] for FPR. Prompt-cluster bootstrap intervals are [0.175, 0.425] and [0.200, 0.475]. It is an individual-response anomaly rule, not a pairwise model-family classifier. At a different query policy, “any of two seed comparisons alerts” occurred in 11/20 positive clusters and 11/20 negative clusters; that policy has 55% cluster recall and 55% cluster false-alarm rate.

## Expanded exploratory features

All expanded features were examined after Experiment 010’s held-out outcomes were available. The 95th percentile calibration-control threshold is applied below, but the feature sweep itself is post hoc. These are exploratory operating points, not confirmation.

| Feature | TP | FP | TN | FN | Recall | FPR | ROC AUC (cluster bootstrap 95%) | Average precision (cluster bootstrap 95%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Punctuation-density difference | 8 | 3 | 37 | 32 | 0.200 | 0.075 | 0.569 [0.474, 0.663] | 0.580 [0.524, 0.688] |
| Mean word-length difference | 11 | 11 | 29 | 29 | 0.275 | 0.275 | 0.544 [0.448, 0.643] | 0.541 [0.482, 0.656] |
| Word-count difference | 0 | 0 | 40 | 40 | 0.000 | 0.000 | 0.496 [0.384, 0.616] | 0.494 [0.446, 0.595] |
| Punctuation-composition L1 | 5 | 11 | 29 | 35 | 0.125 | 0.275 | 0.453 [0.344, 0.567] | 0.474 [0.432, 0.554] |

Punctuation density is the strongest observed ranking signal among the scanned features, but its AUC interval includes 0.5, the recall is 0.20 at the calibration-derived threshold, and 3/40 control comparisons alarm. Its 95% Wilson intervals are [0.105, 0.348] for comparison-level recall and [0.026, 0.199] for comparison-level FPR. Across prompt clusters, 7/20 positive clusters had at least one of two seed pairs alert and 2/20 negative clusters had at least one control alert; the latter Wilson interval is [0.028, 0.301]. This is not evidence of a reliable low-FPR detector.

Mean word length is similarly uncertain and has a 0.275 FPR. Other features, including line/paragraph counts, lexical diversity, repeated-token/bigram rates, refusal markers, and uncertainty markers, showed no convincing ranking separation. Lexical-diversity and repeated-word-rate deltas are algebraic complements in this implementation and are not independent evidence. No multiplicity correction was applied to the exploratory feature sweep.

## Multiple operating points

The following points use thresholds from calibration-control score quantiles; held-out results are shown without choosing a threshold from held-out labels. Full points for every feature are in `results.json`.

| Signal | Calibration control quantile | Threshold | Held-out recall | Held-out FPR |
|---|---:|---:|---:|---:|
| JS | 50% | 0.61234 | 0.425 | 0.625 |
| JS | 75% | 0.67231 | 0.175 | 0.175 |
| JS | 90% | 0.70338 | 0.100 | 0.025 |
| JS | 95% (frozen E010) | 0.74684 | 0.000 | 0.000 |
| Token-count delta | 50% | 10 | 0.100 | 0.150 |
| Token-count delta | 75% | 43 | 0.000 | 0.050 |
| Token-count delta | 90% | 53 | 0.000 | 0.025 |
| Token-count delta | 95% (frozen E010) | 62 | 0.000 | 0.000 |
| Punctuation-density delta | 50% | 0.00375 | 0.725 | 0.650 |
| Punctuation-density delta | 75% | 0.01125 | 0.250 | 0.175 |
| Punctuation-density delta | 90% | 0.01251 | 0.200 | 0.150 |
| Punctuation-density delta | 95% | 0.01422 | 0.200 | 0.075 |

These points show the expected sensitivity/false-alarm tradeoff. They do not identify an operating point that is both useful and validated.

## Low false-positive targets and interpretation

Zero observed errors do not demonstrate a low population FPR. At the original JS and token thresholds, each of the 20-per-arm control groups had 0 alarms; a comparison-level Wilson 95% upper endpoint is 0.161 per arm. Combining 40 correlated control comparisons gives a secondary Wilson upper endpoint near 0.088, but the design has only 20 independent prompt clusters. The cluster-level any-control-alarm bound is also broad. A sub-1% false-positive claim is not statistically supportable.

ROC AUC and average precision are identifiable as descriptive rankings because the held-out sample includes both classes. Their cluster-bootstrap intervals remain broad, and the small number of clusters limits population inference. Precision is prevalence-dependent. Detection delay is undefined: this was a paired one-shot comparison, not a sequential time-series experiment. No validated correctness labels were available, so correctness was not scored.

## Verdict on the three explanations

- **A — too little information in these observations:** consistent with the near-chance lexical and structural rankings, but not proven for all possible signals or models.
- **B — signal exists but the frozen detectors miss it:** punctuation-density ranking is a weak exploratory candidate, but uncertainty, feature multiplicity, and low recall prevent a reliable positive conclusion.
- **C — design and uncertainty constrain the result:** clearly applies. The fixed curated prompts, 20 held-out clusters, only two seeds, small calibration set, and post hoc feature sweep prevent a confirmatory conclusion.

The evidence supports a conditional research follow-up and a no-go for production identity or fraud claims.
