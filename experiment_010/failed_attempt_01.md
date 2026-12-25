# Attempt 01: stopped by memory floor

Count clarification: Q8's log includes one out-of-band short diagnostic request issued during troubleshooting. The 101 logged Q8 generations therefore include 100 benchmark requests plus that diagnostic; all 120 Q4 requests were benchmark requests. No metrics were computed from this attempt.

This preregistered attempt used the original protocol: 20 calibration and 40 evaluation prompt clusters, 96-token cap, context 1024, four CPU threads. It completed all Q4 generations (60 clusters × 2 seeds = 120 requests) and 101 of 120 Q8 requests, then stopped when available system RAM fell below the preregistered 1,536 MB floor. The controller raised `MemoryError` before another request. No result metrics were calculated and no threshold/results were inspected. The local runtime logs `Q4_runtime.log` and `Q8_runtime.log` preserve timings and server diagnostics. The attempt's raw response objects were not checkpointed, so no response-level results are claimed from it.

The current measurement after shutdown was 2,569 MB available; this does not change the observed breach during the run. No process was forcibly terminated by the operator; the runner's `finally` cleanup closed its own runtime after the safety stop.

Reason for protocol version 2: reduce the number of clusters (10 calibration, 20 held-out) while keeping the model, prompts, seeds, sampler, context, token cap, detector definitions, and thresholds-by-calibration method unchanged. This is a resource-driven reduction, not a result-driven change. Version 2 must be frozen before new recorded inference and will report its smaller independent sample size.
