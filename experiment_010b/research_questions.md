# Research questions and analysis boundaries

Experiment 010B asks whether the existing Q4 versus Q8 observations contain a stable signal that separates same-seed cross-quantization response pairs from same-quantization, different-seed controls.

## Competing explanations

1. **Limited information:** the available output summaries may not distinguish the two quantizations on these prompts and settings.
2. **Feature mismatch:** some signal may exist, while the frozen VEYRA behavior rules and the original lexical summaries do not capture it.
3. **Design and uncertainty:** prompt selection, stochastic response variation, small cluster count, or calibration uncertainty may prevent a reliable conclusion.

These explanations are not mutually exclusive. The data cannot establish a general claim about all models or serving systems.

## Comparisons

- Positive cases: Q4 and Q8 outputs for the same prompt cluster and generation seed.
- Negative controls: two seeds from Q4 for one prompt cluster, and two seeds from Q8 for that cluster.
- Calibration controls: same-quantization, different-seed pairs from the 10 calibration prompt clusters.
- Held-out evaluation: 20 disjoint prompt clusters, each with two positive pairs and one control pair for each quantization.

The independent analysis unit is the prompt cluster. Two seeds and multiple pair types inside a prompt cluster are repeated observations, not independent sessions.

## Feature families

The analysis recomputes the original token-distribution Jensen–Shannon distance and token-count difference, then describes character and word counts, lexical diversity, repeated words and bigrams, punctuation, sentence and paragraph structure, list/Markdown structure, and fixed refusal/uncertainty phrase counts. All pair scores are absolute differences except Jensen–Shannon distance and punctuation-distribution L1 distance.

Known-answer correctness is not scored: the prompt set has no verified reference answers or independent answer labels. Format compliance is not scored as pass/fail because prompts do not prescribe a structured output schema. Marker counts are style proxies only.

## Confirmatory boundary

Experiment 010B began after Experiment 010 evaluation results were available. These feature families and their comparisons are therefore post hoc. The analysis keeps the original calibration/evaluation cluster split and derives thresholds from calibration controls only, but that separation does not erase post hoc feature selection. ROC, precision-recall, and thresholded findings here are exploratory and require a fresh preregistered, sealed evaluation for confirmation.
