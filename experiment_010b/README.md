# VEYRA Experiment 010B — signal identifiability and detector diagnosis

This post hoc research analysis audits Experiment 010 and compares within-quantization response variation with Q4-to-Q8 pair differences using derived text features. It adds no inference, model downloads, paid services, or production detector changes.

## Findings in brief

Experiment 010 contains 120 completed generations: 10 calibration and 20 held-out prompt clusters, two seeds per quantization. Its held-out set has 40 paired Q4→Q8 comparisons and 40 same-quantization controls, but only 20 independent prompt clusters. The original lexical JS and token-count detectors each detected 0/40 positive comparisons at their frozen thresholds. The existing VEYRA behavior rule detected 12/40 positives and alerted on 13/40 negative controls.

The expanded feature review is exploratory because it was designed after the held-out outcomes were known. It describes the observed distributions and cluster uncertainty; it does not establish an unbiased new detector or exact model identity.

## Files

- `research_questions.md` — competing explanations and analysis boundaries.
- `data_audit.md` — counts, controls, protocol, integrity checks, and failed attempt.
- `identifiability_analysis.py` — feature extraction from the local raw response checkpoint and reproducible analysis entry point.
- `detector_diagnostics.py` — confusion metrics, ROC/Average Precision, calibration operating points, and prompt-cluster bootstrap.
- `feature_observations.csv` — sanitized numeric pair features; contains no raw prompt or response text.
- `signal_distributions.svg` — held-out pair-score dots and medians for JS, token-count, and punctuation-density signals.
- `results.json` and `results.csv` — reproducible aggregate and per-feature results.
- `statistical_review.md`, `limitations.md`, and `next_experiment_plan.md` — interpretation and boundaries.

## Reproduction

Run the analysis:

```powershell
python experiment_010b\identifiability_analysis.py
```

When the ignored local `experiment_010/benchmark_progress.json` checkpoint is present, the script recomputes every published held-out JS and token-count score from local responses before writing the derived table. Without raw responses, it reads the committed feature-only table and reproduces numeric summaries without model inference. The analysis uses Python's standard library.

Run tests:

```powershell
python -m unittest discover -s tests -v
python integration_test.py
```

No production detection algorithm was changed. This experiment does not start Experiment 011.
