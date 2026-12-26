import csv
import json
import unittest
from pathlib import Path

from experiment_010b.detector_diagnostics import average_precision, confusion, roc_auc
from experiment_010b.identifiability_analysis import (
    FEATURE_NAMES,
    FEATURE_CSV,
    PLOT_SVG,
    js_distance,
    pair_features,
    read_observations,
    response_features,
)
from experiment_010b.detector_diagnostics import analyze


ROOT = Path(__file__).resolve().parents[1]


class Experiment010BTests(unittest.TestCase):
    def test_text_features_are_derived_from_response_content(self):
        sample = "## Note\n- Perhaps uncertain.\n- Same same same"
        features = response_features(sample)
        self.assertEqual(features["character_count"], len(sample))
        self.assertGreater(features["bullet_line_count"], 0)
        self.assertGreater(features["markdown_line_count"], 0)
        self.assertGreater(features["uncertainty_marker_count"], 0)
        self.assertGreater(features["bigram_repetition_rate"], 0)

    def test_pair_scores_are_symmetric_and_zero_for_identical_text(self):
        first = "A short answer."
        second = "A much longer answer, perhaps."
        self.assertEqual(pair_features(first, first)["js"], 0.0)
        self.assertEqual(pair_features(first, first)["word_count_delta"], 0)
        self.assertEqual(pair_features(first, second), pair_features(second, first))
        self.assertGreater(js_distance(first, second), 0.0)

    def test_confusion_metrics_mark_zero_denominators_undefined(self):
        metrics = confusion([1, 1], [0, 0])
        self.assertEqual((metrics["TP"], metrics["FN"]), (0, 2))
        self.assertIsNone(metrics["precision"])
        self.assertEqual(metrics["recall"], 0.0)
        self.assertIsNone(metrics["false_positive_rate"])

    def test_rank_metrics_handle_ties_and_separation(self):
        self.assertEqual(roc_auc([0, 1], [0, 1]), 1.0)
        self.assertEqual(roc_auc([1, 1, 1, 1], [0, 1, 0, 1]), 0.5)
        self.assertEqual(average_precision([0, 1], [0, 1]), 1.0)
        self.assertIsNone(roc_auc([1, 2], [1, 1]))

    def test_published_observations_have_disjoint_prompt_clusters(self):
        self.assertTrue(FEATURE_CSV.exists(), "Run identifiability_analysis.py to build the feature table")
        rows = read_observations(FEATURE_CSV)
        calibration = [row for row in rows if row["split"] == "calibration"]
        evaluation = [row for row in rows if row["split"] == "evaluation"]
        self.assertEqual(len(calibration), 20)
        self.assertEqual(len(evaluation), 80)
        self.assertEqual({row["cluster"] for row in calibration}, set(range(10)))
        self.assertEqual({row["cluster"] for row in evaluation}, set(range(10, 30)))
        self.assertEqual(sum(row["truth"] for row in evaluation), 40)
        self.assertEqual(len(FEATURE_NAMES), len(set(FEATURE_NAMES)))

    def test_recomputed_frozen_counts_use_labels_and_predictions(self):
        rows = read_observations(FEATURE_CSV)
        summary = analyze(rows, FEATURE_NAMES, replicates=60, seed=102)
        metrics = summary["features"]
        self.assertEqual(
            [metrics["js"]["heldout_confusion"][key] for key in ("TP", "FP", "TN", "FN")],
            [0, 0, 40, 40],
        )
        self.assertEqual(
            [metrics["lexical_length_delta"]["heldout_confusion"][key] for key in ("TP", "FP", "TN", "FN")],
            [0, 0, 40, 40],
        )
        self.assertEqual(
            [metrics["baseline_behavior"]["heldout_confusion"][key] for key in ("TP", "FP", "TN", "FN")],
            [12, 13, 27, 28],
        )
        self.assertEqual(metrics["baseline_behavior"]["quantization_control_false_alarms"]["Q4_to_Q4"]["false_alarms"], 8)
        self.assertEqual(metrics["baseline_behavior"]["quantization_control_false_alarms"]["Q8_to_Q8"]["false_alarms"], 5)

    def test_feature_table_contains_no_raw_prompts_or_responses(self):
        with FEATURE_CSV.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames
            self.assertNotIn("prompt", fields)
            self.assertNotIn("response", fields)
            self.assertNotIn("text", fields)
            rows = list(reader)
        self.assertTrue(rows)
        self.assertTrue(all(len(row) == len(fields) for row in rows))

    def test_diagnostic_plot_contains_all_persisted_pair_scores(self):
        self.assertTrue(PLOT_SVG.exists(), "Run identifiability_analysis.py to build the SVG plot")
        svg = PLOT_SVG.read_text(encoding="utf-8")
        self.assertEqual(svg.count("<circle "), 240)
        self.assertEqual(svg.count('data-feature="js"'), 80)
        self.assertEqual(svg.count('data-feature="lexical_length_delta"'), 80)
        self.assertEqual(svg.count('data-feature="punctuation_density_delta"'), 80)
        self.assertIn('data-scenario="Q4_to_Q8"', svg)
        self.assertIn('data-scenario="Q4_to_Q4"', svg)
        self.assertIn('data-scenario="Q8_to_Q8"', svg)

    def test_results_preserve_original_experiment_010_counts(self):
        data = json.loads((ROOT / "experiment_010" / "benchmark_results.json").read_text(encoding="utf-8-sig"))
        for detector, expected in (("distributional_js", (0, 0, 40, 40)),
                                   ("length_delta", (0, 0, 40, 40)),
                                   ("veyra_frozen_behavior", (12, 13, 27, 28))):
            actual = data["summary"]["overall"][detector]
            self.assertEqual(tuple(actual[key] for key in ("TP", "FP", "TN", "FN")), expected)


if __name__ == "__main__":
    unittest.main()
