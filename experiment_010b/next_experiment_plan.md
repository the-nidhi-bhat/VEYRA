# Next experiment plan

## Recommendation

**Conditional go for a narrowly scoped research study; no-go for deployment or model-identity claims.** Experiment 010 shows weak or absent separation for the tested lexical signals and frequent false alarms from the frozen behavior rules. Experiment 010B can diagnose these observations but cannot confirm a new detector because it is post hoc and uses only 20 held-out prompt clusters.

## Graded difficulty

- **Level 0 — same model and quantization:** broaden same-model controls across independently sampled prompt clusters, days, and runtime restarts. This estimates natural variability and false alarms.
- **Level 1 — same checkpoint, different quantization:** already tested only for this Qwen checkpoint at Q4_K_M versus Q8_0. Do not generalize beyond that comparison.
- **Level 2 — different checkpoint in the same family:** recommended minimal positive change for a next study. It requires a separately approved checkpoint download unless a suitable licensed local checkpoint is already available. Keep this result distinct from quantization-only evidence.
- **Level 3 — different model family:** larger resource and licensing scope; defer until a Level 2 protocol demonstrates usable separation.
- **Level 4 — provider routing, degradation, or mixed behavior:** not tested. Requires a controlled, auditable serving setup and should not be simulated as evidence about an external provider.

## Proposed protocol shape

1. Preregister one primary score and operating threshold before opening held-out labels. Use a calibration cohort separate by prompt cluster and session.
2. Obtain approval for one additional same-family checkpoint and verify its license, exact revision, and SHA-256 before inference. Do not start a download as part of this recommendation.
3. Collect unchanged controls for each checkpoint across independent prompt clusters, repeated sessions/restarts, and seeds. Randomize prompt order and balance checkpoint/order effects.
4. Use a sealed held-out set with independent cluster-level labels. Keep all prompts, runs, failures, and exclusions in a manifest; do not count seeds as independent sessions.
5. Budget at least 300 independent negative sessions if aiming for a one-sided 95% upper false-positive bound near 1% after zero false alarms. If clustered sampling is used, plan more and use cluster-aware uncertainty.
6. Report clustered confidence intervals, ROC and precision-recall curves, prevalence-sensitive precision, detection delay where a sequential setup exists, and compute/memory cost. Do not retune after the held-out run begins.
7. Run first as a small resource pilot with explicit RAM stop conditions. Preserve partial data and stop safely if resource headroom is inadequate.

This is planning only. Experiment 011 has not started.
