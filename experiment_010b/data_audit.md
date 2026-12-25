# Experiment 010 data audit

## Source and integrity

The audit used the local `experiment_010/benchmark_progress.json` response checkpoint, committed `benchmark_results.json` and CSV, both preregistered protocol versions, `run_experiment.py`, `postprocess_results.py`, `model_manifest.json`, the failed-attempt note, and the available runtime logs. Raw response text remains local and is not included in the 010B publication. A derived feature-only CSV is used for reproducible statistical summaries.

Both local GGUF files were present and their SHA-256 values matched `model_manifest.json` and the manifest's recorded upstream hashes:

- Q4_K_M: 491,400,032 bytes; `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Q8_0: 675,710,816 bytes; `ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e`.

The manifest records Qwen repository revision `9217f5d` and llama.cpp build 13695 / commit `e4b54f391`. This audit verified local model files against the recorded hashes; it did not fetch or independently re-verify current upstream metadata.

The local Windows CPU runtime archive was also present; its SHA-256 matched the manifest value `cbb5b5b18adf45aa819799d2e202bfaee69a59b2342752577f72233ce5c1842a`.

## Counts and pairing

- Completed protocol v2: 120 generations, 60 per quantization, over 30 prompt clusters and two seeds (`91011`, `91029`).
- Calibration: clusters 0–9, with 20 same-quantization control pairs (10 per quantization).
- Held-out: clusters 10–29 (20 prompt clusters), with 40 Q4→Q8 pairs and 20 controls per quantization.
- Held-out rows: 80 comparisons (40 positive, 40 negative); the two positive seed pairs in each cluster and both control arms share prompt-level dependence.
- Calibration and evaluation cluster IDs are disjoint. The protocol uses the first 10 and next 20 prompts in a fixed hand-authored list, not a randomized prompt sample. There is no separate prompt-selection random seed.

The analysis must resample prompt clusters, not individual comparison rows. Per-comparison Wilson intervals are retained only as secondary descriptive intervals and are not population guarantees.

## Runtime and generation settings

The frozen v2 script uses CPU llama.cpp, one model loaded at a time, context 1024, up to 96 generated tokens, temperature 0.7, top-p 0.9, four inference threads, and the two fixed seeds above. The stored run reports 10,808 generated tokens and approximately 719.1 seconds summed request wall time. The run used a 1,536 MB available-memory safety floor. Recorded per-model peak server working sets were about 565.5 MB for Q4 and 679.9 MB for Q8; these are not total system memory measurements.

## Failed earlier attempt

The earlier 20-calibration / 40-evaluation attempt completed 120 Q4 generations and 101 logged Q8 generations. One Q8 generation was an out-of-band diagnostic, leaving 100 benchmark generations. It stopped at the memory floor, did not persist raw response objects, and did not compute metrics. Its failure note and local runtime logs are preserved. No missing outputs or metrics are imputed into protocol v2.

## Thresholds and reproduction

The v2 script computes Jensen–Shannon and token-count thresholds from same-quantization, different-seed controls in the 10 calibration clusters. Held-out labels are not used to compute these thresholds. Independent recomputation from the stored response checkpoint reproduces every published held-out JS and token-count score and the 0/0/40/40, 0/0/40/40, and 12/13/27/28 confusion counts for the two lexical features and frozen VEYRA behavior flag.

The original 010B analysis is post hoc even though it preserves this split: its expanded feature family was devised after the 010 held-out outcome was known. It does not provide confirmatory performance estimates.
