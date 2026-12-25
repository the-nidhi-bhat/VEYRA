"""Heuristic behavioral anomaly indicators for model responses.

The checks in this module are anomaly indicators only. They do not prove
model substitution or model identity.
"""
from collections import Counter
import re

PROMPT_KEYWORD_STOPWORDS = frozenset({
    "what", "which", "with", "this", "that", "from", "into", "your", "please",
    "return", "object", "keys", "string", "integer", "response", "answer",
    "about", "explain", "sentences", "sentence", "short", "start", "include",
    "question", "value", "values", "each", "have", "must", "only", "using",
    "give", "list", "does", "when", "where", "there", "their", "they", "them",
    "then", "than", "been", "were", "will", "would", "could", "should", "some",
    "more", "most", "very", "just", "also", "such", "like", "make", "made",
    "over", "under", "between", "after", "before", "during", "while",
})

METHOD = "heuristic_behavioral_analysis"
DISCLAIMER = "Heuristic anomaly indicators only; not proof of model substitution or model identity."


class BehavioralFingerprinter:
    def __init__(self, ttr_threshold=0.51, min_words=8, max_repetition_ratio=0.5, require_prompt_overlap=True):
        self.ttr_threshold = ttr_threshold
        self.min_words = min_words
        self.max_repetition_ratio = max_repetition_ratio
        self.require_prompt_overlap = require_prompt_overlap

    def calculate_ttr(self, text: str) -> float:
        words = text.strip().split()
        if not words:
            return 0.0
        return len(set(words)) / len(words)

    def calculate_repetition_ratio(self, text: str) -> float:
        """Fraction of word positions belonging to a bigram that appears >= 2 times."""
        words = [word.lower() for word in text.strip().split()]
        count = len(words)
        if count < 2:
            return 0.0
        bigrams = list(zip(words, words[1:]))
        bigram_counts = Counter(bigrams)
        covered = set()
        for index, bigram in enumerate(bigrams):
            if bigram_counts[bigram] >= 2:
                covered.add(index)
                covered.add(index + 1)
        return len(covered) / count

    @staticmethod
    def extract_prompt_keywords(prompt) -> list:
        if prompt is None:
            return []
        text = prompt if isinstance(prompt, str) else str(prompt)
        keywords = []
        for token in re.findall(r"[a-z]+", text.lower()):
            if len(token) >= 4 and token not in PROMPT_KEYWORD_STOPWORDS and token not in keywords:
                keywords.append(token)
        return keywords

    def evaluate_behavior(self, response_text: str, prompt=None) -> dict:
        if response_text is None:
            text = ""
        elif isinstance(response_text, str):
            text = response_text
        else:
            text = str(response_text)

        ttr = self.calculate_ttr(text)
        word_count = len(text.strip().split())
        repetition_ratio = self.calculate_repetition_ratio(text)
        keywords = self.extract_prompt_keywords(prompt)
        lowered_response = text.lower()
        overlap_keywords = [keyword for keyword in keywords if keyword in lowered_response]

        ttr_triggered = ttr < self.ttr_threshold
        length_triggered = word_count < self.min_words
        repetition_triggered = repetition_ratio > self.max_repetition_ratio
        prompt_checked = bool(self.require_prompt_overlap and keywords)
        prompt_triggered = bool(prompt_checked and not overlap_keywords)

        ttr_check = {
            "triggered": bool(ttr_triggered),
            "ttr": float(ttr),
            "threshold": float(self.ttr_threshold),
            "rule_id": "BEHAVIOR_TTR_LOW",
            "description": "Type-token ratio (unique whitespace words / total words) below the configured diversity threshold.",
        }
        length_check = {
            "triggered": bool(length_triggered),
            "word_count": int(word_count),
            "min_words": int(self.min_words),
            "threshold": int(self.min_words),
            "rule_id": "BEHAVIOR_RESPONSE_TOO_SHORT",
            "description": "Whitespace-delimited response word count below the configured minimum length.",
        }
        repetition_check = {
            "triggered": bool(repetition_triggered),
            "repetition_ratio": float(repetition_ratio),
            "max_repetition_ratio": float(self.max_repetition_ratio),
            "threshold": float(self.max_repetition_ratio),
            "rule_id": "BEHAVIOR_REPETITIVE_OUTPUT",
            "description": "Fraction of word positions belonging to a repeated lowercased word bigram exceeds the configured maximum.",
        }
        prompt_consistency_check = {
            "checked": bool(prompt_checked),
            "triggered": bool(prompt_triggered),
            "require_prompt_overlap": bool(self.require_prompt_overlap),
            "prompt_provided": bool(prompt is not None and str(prompt).strip()),
            "keywords": list(keywords),
            "overlap_keywords": list(overlap_keywords),
            "threshold": "at least one extracted prompt keyword must appear in the response",
            "rule_id": "BEHAVIOR_PROMPT_INCONSISTENT",
            "description": "Checks whether any extracted prompt keyword appears as a substring of the lowercased response.",
        }

        checks = {
            "ttr": ttr_check,
            "length": length_check,
            "repetition": repetition_check,
            "prompt_consistency": prompt_consistency_check,
        }

        rules_triggered = []
        explanations = []
        if ttr_triggered:
            rules_triggered.append("BEHAVIOR_TTR_LOW")
            explanations.append(
                "BEHAVIOR_TTR_LOW (ttr %.4f < threshold %.4f)" % (ttr, self.ttr_threshold)
            )
        if length_triggered:
            rules_triggered.append("BEHAVIOR_RESPONSE_TOO_SHORT")
            explanations.append(
                "BEHAVIOR_RESPONSE_TOO_SHORT (word_count %d < min_words %d)" % (word_count, self.min_words)
            )
        if repetition_triggered:
            rules_triggered.append("BEHAVIOR_REPETITIVE_OUTPUT")
            explanations.append(
                "BEHAVIOR_REPETITIVE_OUTPUT (repetition_ratio %.4f > max_repetition_ratio %.4f)"
                % (repetition_ratio, self.max_repetition_ratio)
            )
        if prompt_triggered:
            rules_triggered.append("BEHAVIOR_PROMPT_INCONSISTENT")
            explanations.append(
                "BEHAVIOR_PROMPT_INCONSISTENT (no overlap between prompt keywords %s and response)"
                % (keywords,)
            )

        if rules_triggered:
            explanation = "Behavioral anomaly indicators triggered: " + "; ".join(explanations) + ". Heuristic indicators only."
        else:
            explanation = "No behavioral anomaly indicators triggered; response passed the configured heuristic checks."

        return {
            "ttr": float(ttr),
            "anomaly_score": float(1.0 - ttr),
            "is_anomaly": 1 if rules_triggered else 0,
            "explanation": explanation,
            "checks": checks,
            "rules_triggered": rules_triggered,
            "method": METHOD,
            "disclaimer": DISCLAIMER,
        }
