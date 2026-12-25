# Limitations

- Only one 0.5B model checkpoint and two quantizations were compared. Quantization is not a proxy for provider fraud or arbitrary model substitution.
- The completed evaluation has 20 prompt clusters, not 300 independent negative sessions. Its uncertainty is broad; a 0/40 false-alarm observation has a Wilson 95% upper endpoint near 8.8% under an independence assumption, and actual observations are clustered.
- The first larger run stopped at the memory safety floor. Its response objects were not persisted, although runtime logs and request counts were preserved. The smaller version 2 run completed separately under a frozen resource-driven protocol.
- Distributional JS and length delta did not detect Q4→Q8 comparisons at thresholds calibrated from same-quantization seed variation. This is a negative result for these features and this setup, not proof quantizations are behaviorally identical.
- Frozen VEYRA behavior rules fired frequently on same-model controls and detected only 12/40 positive pairs; the rule was not designed as a pairwise fingerprint classifier.
- Quality probe scoring was not used as a fingerprint feature; existing deterministic quality probes are narrow keyword/format checks.
- No lightweight semantic representation or sequential detector was tested. No additional embedding model was downloaded.
- Model inference is deterministic for recorded prompts/seeds/settings under the pinned runtime, but cross-runtime and cross-hardware reproducibility has not been tested.
- Upstream model and runtime downloads are excluded from Git. Keep hashes and the ignored local artifacts together for reproduction.
