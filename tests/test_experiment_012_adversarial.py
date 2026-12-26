import unittest

from experiment_012.adversarial_runner import EXPECTED_REJECTIONS, run_adversarial


class Experiment012AdversarialTests(unittest.TestCase):
    def test_all_preregistered_tampering_cases_and_key_compromise_boundary(self):
        result = run_adversarial()
        self.assertEqual(result["rejection_cases_total"], EXPECTED_REJECTIONS)
        self.assertEqual(result["rejection_cases_passed"], EXPECTED_REJECTIONS)
        self.assertTrue(result["baseline_valid_bundle_accepted"])
        self.assertEqual(result["valid_bundle_false_rejections"], 0)
        compromise = result["signing_key_compromise_demonstration"]
        self.assertTrue(compromise["valid_forged_history_accepted_without_independent_checkpoint"])
        self.assertTrue(compromise["forged_history_rejected_with_prior_external_checkpoint"])


if __name__ == "__main__":
    unittest.main()
