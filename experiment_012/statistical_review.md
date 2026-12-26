# Experiment 012 statistical and measurement review

This is a deterministic software security fixture evaluation, not a random sample of attackers. Inferential confidence intervals and population success-rate claims are not appropriate.

## Verification outcomes

- One valid 48-record Experiment 011 demo bundle was accepted with an independent checkpoint and without one. False rejections: 0/1 valid reference bundle.
- Fourteen preregistered tampering/invalid-input cases were rejected with their expected error classes: 14/14 fixture cases. This is exact test coverage only, not an empirical 100% attacker-detection rate.
- The older valid bundle was rejected when checked against a separately held newer checkpoint.
- Simulated signing-key compromise produced a valid forged history accepted when only the corresponding public key was supplied. The same history was rejected against the previously held checkpoint (`CHECKPOINT_MISMATCH`). This is a demonstrated trust limitation, not a successful detection claim.
- Legacy HMAC ledger export was accepted after local HMAC verification, and source ledger bytes remained unchanged. A corrupted source ledger was refused without repair.

The detailed case names and observed failure codes are in `adversarial_results.json`.

## Resource measurements

For the deterministic 48-record fixture on the execution machine:

- Signed bundle size: 69,002 bytes.
- Export time: 0.455 seconds.
- Verification time with independent checkpoint: 0.437 seconds.
- Peak Python-traced allocation during adversarial runner: 1,064,431 bytes.

These measurements include local filesystem effects and the implementation’s Python work. `tracemalloc` is not process RSS. They do not estimate throughput for large histories or constrained hardware.

## Interpretation

All successful tamper fixtures fail closed on a specific hash, schema, key, signature, manifest, or checkpoint condition. Rejection depends on the verifier receiving the correct trusted public key. Rollback/truncation detection additionally requires a newer checkpoint received through a separately trusted channel. A signer with a compromised key can create a cryptographically valid alternative history when no independent checkpoint constrains it. Whole-bundle deletion cannot be detected if the verifier does not know a bundle or checkpoint should exist.
