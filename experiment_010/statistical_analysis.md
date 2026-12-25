# Statistical analysis

## Counts and uncertainty

The evaluation has 20 independent prompt clusters, 40 paired Q4→Q8 comparisons, 20 Q4→Q4 controls, and 20 Q8→Q8 controls. Two seeds per prompt are repeated measures and are not independent sessions. The combined binary evaluation has 40 positive and 40 negative comparisons.

- Frozen VEYRA behavior: TP=12, FP=13, TN=27, FN=28; precision 0.48; recall 0.30; specificity 0.675; FPR 0.325. Descriptive Wilson 95% intervals: recall [0.181, 0.454], FPR [0.201, 0.480]. Cluster bootstrap (10,000 prompt-cluster resamples, seed 91110): recall [0.175, 0.425], FPR [0.175, 0.475].
- Distributional JS: TP=0, FP=0, TN=40, FN=40; precision undefined; recall 0; FPR 0. Wilson intervals for both zero-of-40 rates are [0, 0.088]. Cluster bootstrap is degenerate at [0,0] because every sampled cluster has the same outcome; it should not be interpreted as zero uncertainty.
- Length delta: same confusion counts and intervals as JS.
- Per-control arm, 0/20 candidate false alarms gives a Wilson 95% upper endpoint of 0.161. No claim of a sub-1% production false-alarm rate is warranted.

JS AUC was 0.415 (Cliff's delta −0.17); token-count-delta AUC was 0.51375 (Cliff's delta 0.0275). AUC is descriptive with clustered, repeated observations and is not a confirmatory population estimate.

## Runtime and cost

The completed run made 120 model generations: 40 calibration generations and 80 held-out generations. Maximum generation was 96 tokens. The JSON records 10,808 generated tokens total. Per-request wall times averaged 7.096 seconds for Q4 and 4.889 seconds for Q8; summed request wall time was approximately 719 seconds. Runtime logs report approximately 424.7 seconds of generation time for Q4 and 292.4 seconds for Q8. Peak sampled server working sets were 565.5 MB and 679.9 MB respectively. Monetary inference cost was zero; this excludes electricity and hardware wear.

Detection delay is not estimated: this was a one-shot paired-output comparison, not a sequential monitoring experiment. A comparison required two generated responses (same-seed Q4 and Q8); repeated seeds are paired within cluster.

## Limitations

The 20 prompt clusters are a small curated set, and the two seeds per prompt share prompt content. Bootstrap resampling at the prompt-cluster level addresses this dependence only partially. Q4 and Q8 are quantizations of the same checkpoint; this tests quantization-induced behavioral differences, not model substitution. Output sampling and runtime are local and fixed. No threshold was tuned on evaluation labels, and no semantic model was used.
