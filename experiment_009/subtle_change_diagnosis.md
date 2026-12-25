# Subtle-change diagnosis

## Reproduction

The existing subtle case is the response `Plants use sunlight to make glucose through photosynthesis.` for the photosynthesis probe. It satisfies the deterministic quality probe and has no low-TTR, short-length, repeated-bigram, or missing-prompt-keyword trigger. As a result, it produces no alert. This is a detector-definition limitation, not evidence that the response is equivalent to a normal response.

## Deterministic strength sweep

Using seed 9009, the diagnostic sweep applies one through eight repeated insertions of the token `uncertain` to the same semantically correct response. This is a feature sensitivity probe only; repetition is not treated as an equivalent model substitution.

| Insertions | TTR | Repetition ratio | Behavioral alert |
|---:|---:|---:|---|
| 1 | 1.000 | 0.000 | no |
| 2 | 0.900 | 0.000 | no |
| 3 | 0.818 | 0.273 | no |
| 4 | 0.750 | 0.333 | no |
| 5 | 0.692 | 0.385 | no |
| 6 | 0.643 | 0.429 | no |
| 7 | 0.600 | 0.467 | no |
| 8 | 0.563 | 0.500 | no |

The exact values are stored in `diagnostic_sweep.json`. This sweep remains above the configured TTR threshold (0.51); repeated-bigram coverage reaches but does not exceed its strict 0.5 threshold. No current behavioral rule triggers. A candidate feature or threshold change would need a separately named detector and a new preregistered evaluation; this checkpoint does not replace the current detector.

## Other investigated factors

- Current behavioral features: whitespace TTR, word count, repeated-bigram position coverage, and prompt keyword overlap.
- The latency baseline is unrelated to the subtle case: all such responses use normal synthetic latency, and the 0.5 s demo threshold is frozen from 40 normal samples.
- The quality probe checks presence of broad concept terms, not semantic equivalence or model identity.
- Alert aggregation ORs triggered behavioral, latency, quality and provider-error rules. The miss persists because no component emits a trigger.
- Forty positive examples are repeated instances of the same perturbation family, not 40 independent model calls. They have limited statistical power and substantial dependence.
- No model or embedding download was needed or performed.

Root cause: the stated subtle perturbation preserves all measured features and passes the narrow quality probe. The evidence supports a measurement coverage gap, not a claim about hidden model substitution.
