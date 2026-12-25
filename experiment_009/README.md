# VEYRA Experiment 009

This directory records the independent checkpoint audit and deterministic diagnostics for the current PS7 prototype. All benchmark findings here are synthetic and do not imply performance on real models.

Reproduce from the project root with:

```powershell
python -m unittest discover -s tests -v
python integration_test.py
python experiment_008.py
python -m unittest tests.test_experiment_009 -v
```

The existing Experiment 008 raw outputs and historical invalid outputs are preserved. Experiment 009 reports deviations and limitations rather than retuning the original detector.
