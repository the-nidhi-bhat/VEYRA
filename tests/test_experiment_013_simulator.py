import unittest

from experiment_013.simulator import AdversarialProvider, PROMPT_SUITES, SCENARIOS


class Experiment013SimulatorTests(unittest.TestCase):
    def test_truth_is_separate_from_detector_observations(self):
        provider = AdversarialProvider("metadata_substitution", 41002)
        session = provider.run_session()
        self.assertEqual(len(session.observations), 8)
        self.assertEqual(session.scenario, "metadata_substitution")
        self.assertEqual(session.session_id, session.observations[0].session_id)
        self.assertTrue(provider.evaluator_truth()["model_change"])
        for observation in session.observations:
            self.assertFalse(hasattr(observation, "ground_truth"))
            self.assertFalse(hasattr(observation, "scenario"))

    def test_seed_replay_is_deterministic_and_scenario_changes_only_observations(self):
        left = AdversarialProvider("intermittent_slowdown", 41003).run_session()
        right = AdversarialProvider("intermittent_slowdown", 41003).run_session()
        self.assertEqual(left, right)
        self.assertEqual(left.ground_truth, right.ground_truth)
        other = AdversarialProvider("honest_provider", 41003).run_session()
        self.assertEqual(left.prompt_suite, other.prompt_suite)
        self.assertEqual(left.concurrency, other.concurrency)
        self.assertNotEqual(left.observations, other.observations)

    def test_prompt_suites_and_concurrency_strata_are_represented(self):
        sessions = [AdversarialProvider("honest_provider", 42000 + i).run_session() for i in range(48)]
        self.assertEqual({item.prompt_suite for item in sessions}, set(PROMPT_SUITES))
        self.assertEqual({item.concurrency for item in sessions}, {1, 4, 8})
        self.assertEqual(set(SCENARIOS), {
            "honest_provider", "metadata_substitution", "intermittent_substitution", "latency_inflation",
            "intermittent_slowdown", "throughput_reduction", "rate_limiting", "timeouts",
            "quality_degradation", "mixed_attack", "probe_evasion",
        })

    def test_probe_evasion_is_missing_coverage_not_a_fraud_claim(self):
        provider = AdversarialProvider("probe_evasion", 41004)
        session = provider.run_session()
        truth = provider.evaluator_truth()
        self.assertTrue(truth["probe_evasion"])
        self.assertGreaterEqual(truth["missing_probe_count"], 1)
        self.assertTrue(all(item.source == "simulated_experiment_013" for item in session.observations))


if __name__ == "__main__":
    unittest.main()
