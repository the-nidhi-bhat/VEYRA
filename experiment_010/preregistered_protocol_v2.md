# Experiment 010 preregistration, version 2

Frozen after attempt 01 stopped at the preregistered memory floor and before any attempt 01 outcome metrics were computed or reviewed. Version 1 remains preserved in `preregistered_protocol.md`; attempt 01 details are in `failed_attempt_01.md`.

- Objective: compare black-box outputs from the same Qwen2.5-0.5B-Instruct checkpoint in Q4_K_M and Q8_0. Quantization differences are behavioral changes, not proof of provider fraud or exact model identity.
- Primary metric: recall for paired Q4→Q8 comparisons at the 95th percentile distributional Jensen–Shannon threshold frozen from same-quantization, different-seed calibration controls. Also report false-positive rate on Q4→Q4 and Q8→Q8 controls.
- Independent unit: prompt cluster. Two seeds within a cluster are repeated paired observations, never counted as independent sessions for inference claims.
- Data: first 10 of 30 selected prompt clusters are calibration; last 20 are held-out evaluation. Each cluster gets two seeds for each quantization. Positive comparisons pair Q4 and Q8 at the same prompt and seed; controls compare two seeds within one quantization.
- Sampling: runtime llama.cpp server, CPU only; context 1024, at most 96 output tokens, temperature 0.7, top-p 0.9, four threads, fixed seeds 91011 and 91029. One model loaded at a time.
- Features: frozen VEYRA behavioral flags; absolute lexical token-count delta with its threshold frozen from calibration same-model controls; distributional lexical Jensen–Shannon distance with its threshold frozen from calibration same-model controls. No semantic model and no sequential detector.
- Budget: 10 calibration clusters, 20 evaluation clusters; 120 generations (30 clusters × two quantizations × two seeds). Estimate 10–15 minutes CPU time from attempt 01. Each generation capped at 96 tokens.
- Uncertainty: report per-comparison Wilson 95% intervals as descriptive only and cluster bootstrap intervals by resampling prompt clusters with seed 91110. The small 20-cluster evaluation is exploratory and cannot establish a production false-positive rate.
- Minimum useful exploratory effect: >=0.20 recall and >=0.20 recall gain over frozen VEYRA behavior at observed same-model FPR <=0.20. Not a production gate.
- Stop immediately if available physical memory falls below 1,536 MB, a checksum differs, runtime exits, or repeated requests fail. No early stopping based on metric direction.
- Preserve all output and errors in `benchmark_progress.json` and final result files. No threshold or feature changes after evaluation begins.
