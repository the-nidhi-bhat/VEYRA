# Next experiment recommendation

## Go/no-go

No-go for Experiment 010 as a real-world detection-performance claim. Go for a narrowly scoped, preregistered detector study after defining independently sampled sessions and controls.

## Recommended design

1. Keep the current detector frozen as the baseline.
2. Add a separately named candidate feature set (for example, response-length distribution and semantic consistency only if a defensible local method is available); do not silently change existing rules.
3. Use independent prompt/session clusters, with calibration and held-out evaluation separated before labels are inspected.
4. Set a primary target and sample size in advance. For a <1% false-alarm upper bound, collect at least 300 independent negative sessions with zero false alarms, then expand if any occur.
5. Include graded perturbations, normal variability, provider errors, and timeouts. Label each observation independently of detector output.
6. Report per-scenario confusion matrices, Wilson/exact intervals, clustered uncertainty, runtime, and all failed cases.
7. Analyze existing licensed real-model datasets without generating new outputs. Do not download models or call paid APIs.

Experiment 010 should not begin until the evaluation protocol, data provenance, and independent sampling plan are reviewed.
