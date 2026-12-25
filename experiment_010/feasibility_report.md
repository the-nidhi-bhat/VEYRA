# Feasibility report

## Hardware and runtime

User-verified Windows 10 system: Intel Core i5-13420H, 8 physical cores / 12 logical processors, 15.71 GB installed RAM, and 175.67 GB free C: storage at the user's measurement. Python 3.11.9. This sandbox could not query WMI; at experiment runtime, Win32 `GlobalMemoryStatusEx` measured 2,831 MB available before Q4 and 3,378 MB before Q8. The live memory floor was 1,536 MB.

The official Qwen files are 491,400,032 bytes (Q4_K_M) and 675,710,816 bytes (Q8_0). Both matched the official upstream SHA-256 values. The official llama.cpp Windows x64 CPU release archive is 27,777,799 bytes and matched the GitHub-provided digest. Runtime: 1.2.0-dev, build 13695, commit `e4b54f391`, MIT licensed. Model license: Apache-2.0. No Python package was installed and no unrelated model was downloaded.

## Execution feasibility

A preliminary Q4 CLI inference completed at 23.7 generated tokens/second. The first full design stopped safely during Q8 because available RAM fell below its 1,536 MB floor after 120 Q4 and 101 Q8 completed requests; no metrics were computed. The failure and logs are preserved in `failed_attempt_01.md` and the attempt 01 runtime logs.

After that stop, protocol version 2 was frozen with a smaller 10-calibration / 20-evaluation prompt-cluster budget. All 120 planned model generations completed. Peak sampled server working sets were 565.5 MB (Q4) and 679.9 MB (Q8). No inference process overlapped between quantizations. Peak process memory is not the same as total system memory.

## Reproduction

From project root, after the authorized ignored model/runtime artifacts are present:

```powershell
python experiment_010\run_experiment.py
python experiment_010\postprocess_results.py
```

The runner verifies model hashes, samples current free memory before each request, uses localhost only, and checkpoints outputs to `benchmark_progress.json`. Runtime/model binaries are ignored by Git.
