import unittest

from experiment_011.quality_suite import TASKS
from experiment_011.simulator import SCENARIOS, SimulatedProvider


class Experiment011SimulatorTests(unittest.TestCase):
    def test_each_scenario_has_out_of_band_labels_and_normal_control(self):
        self.assertIn("no_change_control", SCENARIOS)
        self.assertEqual(len(SCENARIOS), 11)
        for index, scenario in enumerate(SCENARIOS):
            provider = SimulatedProvider(scenario, 92000 + index, index)
            observations = provider.run_session()
            truth = provider.evaluator_labels()
            self.assertEqual(len(observations), len(TASKS) + 1)
            self.assertNotIn("scenario", observations[0].__dataclass_fields__)
            self.assertNotIn("ground_truth", observations[0].__dataclass_fields__)
            self.assertEqual(truth["model_change"], scenario in ("full_substitution", "intermittent_substitution", "mixed_attack"))

    def test_seeds_reproduce_session_observations(self):
        first = SimulatedProvider("intermittent_slowdown", 93001).run_session()
        second = SimulatedProvider("intermittent_slowdown", 93001).run_session()
        self.assertEqual([o.public_dict() for o in first], [o.public_dict() for o in second])


if __name__ == "__main__":
    unittest.main()
