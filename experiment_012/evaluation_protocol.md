# Experiment 012 preregistered verification protocol

**Status:** frozen before implementation of the new signed bundle and before adversarial outcomes are generated. This is a deterministic software security evaluation, not a statistical estimate of real-world attacker success.

**Protocol amendment before the complete adversarial run:** add one explicit unsupported-signature-algorithm case because verifier requirements call it out separately from unsupported schema. The frozen set is now 14 rejection cases plus one key-compromise trust-boundary demonstration. No thresholds or prior case definitions changed, and no complete-suite outcomes were used to make this amendment.

## Questions and success criteria

1. Does a valid portable bundle verify using only its files, Python, the pinned Ed25519 library, and separately supplied trust files, without starting VEYRA’s dashboard?
2. Do the verifier and bundle reject each of 14 predeclared attacks with a specific nonzero status and non-secret error classification?
3. Do ordinary Experiment 008–011 HMAC records remain byte-identical and unchanged? Are legacy records exportable only after the existing ledger verifier succeeds, without claiming old HMAC records were signed?

Pass means a valid bundle succeeds and all applicable modified/unsupported/tampered cases fail. Key-compromise and total-withholding cases are intentionally reported as not fully detectable under the stated trust model, rather than counted as verifier successes.

## Frozen attack fixtures

Use deterministic temporary keys and one fixed local Experiment 011 demo ledger fixture. Rejection cases: (1) change latency; (2) change provider; (3) change alert reason; (4) delete an interior record; (5) reorder records; (6) duplicate a record; (7) replace signature; (8) substitute untrusted public key; (9) truncate the ledger/bundle; (10) provide an older valid bundle against a newer separately trusted checkpoint; (11) corrupt checkpoint; (12) unsupported schema; (13) malformed/noncanonical serialized record; (14) unsupported signature algorithm. Case (15) uses the signing key to produce a second internally valid history and demonstrates that it verifies without an independent checkpoint but is rejected against the prior external checkpoint. Total: 14 expected rejections and one documented trust-boundary demonstration; no claims are generalized beyond these fixtures.

## Measurements

Report valid-bundle acceptance, rejection count by attack and reason, false rejection of valid baseline, export time, verification time, bundle byte size, Python-traced peak allocation, and compatibility outcomes. Use `time.perf_counter` and `tracemalloc`; state that these do not represent total process RSS. No confidence intervals or success-rate inference are appropriate for this deterministic fixture set. A 100% fixture rejection count is coverage of these tests only.

## Integrity and stopping rules

The final protocol and schema documents are committed before implementation. Do not weaken validation or alter test fixtures after observing failures merely to obtain passing counts. Fix implementation defects, retain failure evidence, and rerun the complete frozen fixture suite. Stop bundle generation if the source HMAC ledger fails its existing verification. Never repair it or silently generate a replacement key. Temporary signing keys are destroyed only with the temporary test directory after results are recorded; no test key enters a bundle or repository.

## Trust boundary

The verifier’s trust key and freshness checkpoint are supplied separately from the bundle under test. A bundle without an independently known checkpoint can be internally valid yet old or incomplete. No network timestamping, public release, model download, or paid service is part of this evaluation.
