# Experiment 010 preregistered protocol

Status: frozen before inference and before final evaluation outputs are collected. Model comparisons are exploratory and do not establish provider identity.

- Models: the same official Qwen2.5-0.5B-Instruct weights in Q4_K_M and Q8_0 GGUF, pinned to the recorded upstream revision and SHA-256 values in `model_manifest.json`.
- Runtime: CPU-only llama.cpp; one model loaded at a time; context 1024; maximum output 96 tokens; temperature 0.7, top-p 0.9; explicit seeds; 4 inference threads. No model/API calls outside localhost.
- Primary metric: paired ROC-free detection sensitivity at a threshold frozen using calibration prompt clusters, reported as recall for Q4→Q8 with Q4→Q4 negative controls. Also report Q8→Q8 controls. No threshold adjustment after final evaluation begins.
- Unit of independence: prompt cluster. Repeated seeds/responses within a prompt cluster are repeated measures, not independent sessions. Confidence intervals are cluster-level bootstrap intervals (resample prompt clusters), with per-trial Wilson intervals labeled secondary.
- Design: disjoint calibration and final prompt-cluster sets generated from a fixed seed. Each cluster has matched Q4 and Q8 responses at the same seed. Controls compare same quantization across seeds; positive comparisons use Q4 versus Q8. Keep prompt order and sampling settings identical across quantizations.
- Baselines/features: (1) frozen VEYRA detector and its existing rules unchanged; (2) length/lexical summary; (3) distributional lexical feature vector with a threshold calibrated only on calibration clusters. No semantic model or extra model dependency. Sequential detector is omitted unless independent time-series evidence justifies it.
- Budget: at most 20 calibration clusters and 40 held-out clusters, 2 seeds each, three comparisons per cluster/seed; bounded 96 generated tokens per call. Stop sooner on memory pressure, runtime instability, or any checksum/runtime mismatch.
- Minimum useful effect: at least 0.20 absolute paired recall gain over the frozen detector while the cluster-bootstrap 95% upper bound for same-model false-alarm rate remains below 0.20. This is an exploratory utility gate, not a production criterion.
- Stopping: no early stopping based on metric direction. Stop for available RAM below 1.5 GB, model load errors, corrupted checksums, or repeated inference failures. Record all attempts and failures.
- Analysis: report TP/FP/TN/FN, undefined ratios, paired cluster counts, FPR, cluster bootstrap and Wilson intervals, detection delay by query order, calls/tokens, wall/CPU time, and peak process working set. Quantization differences are treated only as behavioral changes.
