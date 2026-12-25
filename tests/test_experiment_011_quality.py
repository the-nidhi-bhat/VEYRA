import unittest

from experiment_011.quality_suite import score, summarize


class Experiment011QualityTests(unittest.TestCase):
    def test_format_missing_and_scoring_outcomes_are_separate(self):
        malformed = score("json_status", "not-json")
        missing = score("arith_add", None)
        unknown = score("unknown-task", "42")
        summary = summarize([malformed, missing, unknown])
        self.assertEqual(malformed["status"], "format_failure")
        self.assertEqual(missing["status"], "missing_response")
        self.assertEqual(unknown["status"], "scoring_failure")
        self.assertEqual(summary["format_failure_rate"], 1.0)
        self.assertEqual(summary["missing_responses"], 1)
        self.assertEqual(summary["scoring_failures"], 1)


if __name__ == "__main__":
    unittest.main()
