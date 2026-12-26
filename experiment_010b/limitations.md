# Limitations

- Only Q4_K_M and Q8_0 quantizations of one Qwen2.5-0.5B-Instruct checkpoint were tested. No different checkpoint, model family, provider routing, or real provider degradation was evaluated.
- The held-out set contains 20 prompt clusters. It is a small, curated, fixed prompt list; two seeds and multiple comparisons within a prompt are dependent repeated observations.
- Experiment 010B is post hoc. The expanded feature family and its exploratory summaries were chosen after the original evaluation. Calibration-only thresholds reduce direct label leakage but do not make feature discovery confirmatory.
- Calibration has only 10 prompt clusters and 20 negative control pairs. Its empirical 95th-percentile threshold is unstable; threshold uncertainty is not fully propagated into the held-out bootstrap intervals.
- Cluster bootstrap intervals are based on only 20 held-out clusters and cannot establish a low operational false-positive rate. A 0/20 false-alarm arm has a broad Wilson interval; no sub-1% claim is supported.
- The classes are artificially balanced. Precision and average precision at this prevalence do not describe deployment prevalence.
- Lexical, structural, and marker features are shallow style summaries. They do not establish semantic correctness or exact model identity. Refusal and uncertainty markers can occur in ordinary answers and are not validated classifiers.
- No verified reference answers exist for the prompt set, so factual correctness was not evaluated.
- The raw output checkpoint is local and ignored by Git. The committed feature-only table supports reproduction of numeric summaries, but not independent re-extraction from raw response text without the local checkpoint or a rerun of inference.
- Existing Wilson intervals treat comparisons as independent and are reported only as descriptive secondary quantities. Cluster bootstrap accounts for prompt grouping but remains uncertain at this sample size.
- Runtime and model hashes were checked against the recorded manifest locally. This analysis does not independently establish current upstream provenance or generalize across runtime versions and hardware.
