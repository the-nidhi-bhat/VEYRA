# VEYRA Experiment 010 — real-model fingerprinting

This CPU-only exploratory comparison used Qwen2.5-0.5B-Instruct in Q4_K_M and Q8_0 through a checksum-verified local llama.cpp runtime. It compares quantization-induced output changes against same-quantization, different-seed controls. It does not test or prove provider misconduct or exact model identity.

The first preregistered run stopped at its RAM safety floor and is preserved in `failed_attempt_01.md` and the attempt 01 runtime logs. Version 2 was preregistered before its completed run, using 10 calibration and 20 held-out prompt clusters. Results and exact hashes are in `benchmark_results.json`, `benchmark_results.csv`, and `model_manifest.json`.

Headline result: distributional JS and length delta each detected 0/40 Q4→Q8 comparisons; frozen VEYRA behavior rules detected 12/40 while triggering on 13/40 same-model controls. The result is negative and small-sample; it does not show that Q4 and Q8 are identical.

Reproduce from project root:

```powershell
python experiment_010\run_experiment.py
python experiment_010\postprocess_results.py
python -m unittest discover -s tests -v
python integration_test.py
```

The model/runtime binaries live in Git-ignored `models/` and `runtime/` subdirectories. No global Python packages were installed, and no paid services or external inference APIs were used.
