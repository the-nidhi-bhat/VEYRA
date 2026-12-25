import json
import unittest

from alert_engine import AlertEngine
from fingerprinting import BehavioralFingerprinter

NORMAL_RESPONSE = (
    "This is a high quality response to your query: 'Photosynthesis' "
    "containing diverse vocabulary structures."
)
DEGRADED_RESPONSE = " ".join(["degraded"] * 9)
FACTUAL_PROMPT = "Explain what photosynthesis is in two or three sentences."
NORMAL_OBSERVATION = {
    "observation_id": "OBS-BEHAVIOR-1",
    "provider": "SyntheticMock",
    "claimed_model": "DEMO-MOCK",
    "source": "synthetic",
    "timestamp_utc": "2026-12-24T00:00:00+00:00",
}


class BehavioralMonitorTests(unittest.TestCase):
    def test_normal_response_no_behavioral_alert(self):
        fingerprinter = BehavioralFingerprinter()
        result = fingerprinter.evaluate_behavior(NORMAL_RESPONSE, prompt="Photosynthesis")

        self.assertGreaterEqual(result["ttr"], 0.51)
        self.assertAlmostEqual(result["anomaly_score"], 1.0 - result["ttr"])
        self.assertEqual(result["is_anomaly"], 0)
        self.assertEqual(result["rules_triggered"], [])
        for name in ("ttr", "length", "repetition", "prompt_consistency"):
            self.assertIn(name, result["checks"])
            self.assertFalse(result["checks"][name]["triggered"], name)
        self.assertEqual(result["checks"]["length"]["word_count"], 14)
        self.assertEqual(result["checks"]["repetition"]["repetition_ratio"], 0.0)
        self.assertTrue(result["checks"]["prompt_consistency"]["checked"])
        self.assertEqual(
            result["checks"]["prompt_consistency"]["overlap_keywords"],
            ["photosynthesis"],
        )
        self.assertEqual(result["method"], "heuristic_behavioral_analysis")
        self.assertEqual(
            result["disclaimer"],
            "Heuristic anomaly indicators only; not proof of model substitution or model identity.",
        )
        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=result
        )
        self.assertEqual(alerts, [])

        # Legacy call without a prompt still works and performs no prompt check.
        legacy = fingerprinter.evaluate_behavior(NORMAL_RESPONSE)
        self.assertEqual(legacy["is_anomaly"], 0)
        self.assertAlmostEqual(legacy["anomaly_score"], 1.0 - legacy["ttr"])
        self.assertFalse(legacy["checks"]["prompt_consistency"]["checked"])
        self.assertFalse(legacy["checks"]["prompt_consistency"]["triggered"])
        json.dumps(result)

    def test_ttr_baseline_preserved_and_alerts(self):
        fingerprinter = BehavioralFingerprinter()
        self.assertEqual(fingerprinter.ttr_threshold, 0.51)

        result = fingerprinter.evaluate_behavior(DEGRADED_RESPONSE, prompt="Photosynthesis")
        for key in ("ttr", "anomaly_score", "is_anomaly", "explanation"):
            self.assertIn(key, result)
        self.assertLess(result["ttr"], 0.51)
        self.assertAlmostEqual(result["anomaly_score"], 1.0 - result["ttr"])
        self.assertAlmostEqual(result["anomaly_score"], 1.0 - 1.0 / 9.0)
        self.assertEqual(result["is_anomaly"], 1)
        self.assertTrue(result["checks"]["ttr"]["triggered"])
        self.assertEqual(result["checks"]["ttr"]["rule_id"], "BEHAVIOR_TTR_LOW")
        self.assertEqual(result["checks"]["ttr"]["threshold"], 0.51)
        self.assertIn("BEHAVIOR_TTR_LOW", result["rules_triggered"])
        self.assertIn("BEHAVIOR_TTR_LOW", result["explanation"])

        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=result
        )
        ttr_alerts = [a for a in alerts if a["rule_id"] == "BEHAVIOR_TTR_LOW"]
        self.assertEqual(len(ttr_alerts), 1)
        self.assertEqual(ttr_alerts[0]["category"], "behavioral_anomaly")

        lenient = BehavioralFingerprinter(ttr_threshold=0.1).evaluate_behavior(DEGRADED_RESPONSE)
        self.assertFalse(lenient["checks"]["ttr"]["triggered"])
        self.assertEqual(lenient["checks"]["ttr"]["threshold"], 0.1)

    def test_response_length_check(self):
        fingerprinter = BehavioralFingerprinter()
        short = fingerprinter.evaluate_behavior("Too short.")
        length_check = short["checks"]["length"]
        self.assertTrue(length_check["triggered"])
        self.assertEqual(length_check["word_count"], 2)
        self.assertEqual(length_check["min_words"], 8)
        self.assertEqual(length_check["rule_id"], "BEHAVIOR_RESPONSE_TOO_SHORT")
        self.assertIn("BEHAVIOR_RESPONSE_TOO_SHORT", short["rules_triggered"])
        self.assertIn("BEHAVIOR_RESPONSE_TOO_SHORT", short["explanation"])

        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=short
        )
        length_alerts = [
            a for a in alerts if a["rule_id"] == "BEHAVIOR_RESPONSE_TOO_SHORT"
        ]
        self.assertEqual(len(length_alerts), 1)
        alert = length_alerts[0]
        self.assertIn("BEHAVIOR_RESPONSE_TOO_SHORT", alert["message"])
        self.assertIn("word count 2", alert["message"])
        self.assertIn("minimum 8", alert["message"])
        self.assertEqual(alert["evidence"]["word_count"], 2)
        self.assertEqual(alert["evidence"]["min_words"], 8)
        self.assertEqual(alert["evidence"]["triggered"], True)

        empty = fingerprinter.evaluate_behavior("")
        self.assertTrue(empty["checks"]["length"]["triggered"])
        self.assertEqual(empty["checks"]["length"]["word_count"], 0)

        normal = fingerprinter.evaluate_behavior(NORMAL_RESPONSE, prompt="Photosynthesis")
        self.assertFalse(normal["checks"]["length"]["triggered"])

        custom = BehavioralFingerprinter(min_words=20).evaluate_behavior(
            NORMAL_RESPONSE, prompt="Photosynthesis"
        )
        self.assertTrue(custom["checks"]["length"]["triggered"])
        self.assertEqual(custom["checks"]["length"]["min_words"], 20)

    def test_repetition_check(self):
        fingerprinter = BehavioralFingerprinter()
        repeated = fingerprinter.evaluate_behavior(DEGRADED_RESPONSE)
        rep = repeated["checks"]["repetition"]
        self.assertEqual(rep["repetition_ratio"], 1.0)
        self.assertEqual(rep["max_repetition_ratio"], 0.5)
        self.assertTrue(rep["triggered"])
        self.assertEqual(rep["rule_id"], "BEHAVIOR_REPETITIVE_OUTPUT")
        self.assertIn("BEHAVIOR_REPETITIVE_OUTPUT", repeated["rules_triggered"])

        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=repeated
        )
        rep_alerts = [
            a for a in alerts if a["rule_id"] == "BEHAVIOR_REPETITIVE_OUTPUT"
        ]
        self.assertEqual(len(rep_alerts), 1)
        alert = rep_alerts[0]
        self.assertIn("BEHAVIOR_REPETITIVE_OUTPUT", alert["message"])
        self.assertIn("repetition ratio 1.0000", alert["message"])
        self.assertIn("maximum 0.5000", alert["message"])
        self.assertEqual(alert["evidence"]["repetition_ratio"], 1.0)
        self.assertEqual(alert["evidence"]["max_repetition_ratio"], 0.5)

        normal = fingerprinter.evaluate_behavior(NORMAL_RESPONSE, prompt="Photosynthesis")
        self.assertEqual(normal["checks"]["repetition"]["repetition_ratio"], 0.0)
        self.assertFalse(normal["checks"]["repetition"]["triggered"])

        partial_text = "alpha beta gamma delta epsilon alpha beta gamma"
        partial = fingerprinter.evaluate_behavior(partial_text)
        self.assertAlmostEqual(partial["checks"]["repetition"]["repetition_ratio"], 6.0 / 8.0)
        self.assertTrue(partial["checks"]["repetition"]["triggered"])

        all_bigrams_repeated = fingerprinter.evaluate_behavior(
            "alpha beta gamma delta alpha beta gamma delta"
        )
        self.assertEqual(
            all_bigrams_repeated["checks"]["repetition"]["repetition_ratio"], 1.0
        )

        lenient = BehavioralFingerprinter(max_repetition_ratio=0.9).evaluate_behavior(partial_text)
        self.assertFalse(lenient["checks"]["repetition"]["triggered"])

        single = fingerprinter.evaluate_behavior("Single")
        self.assertEqual(single["checks"]["repetition"]["repetition_ratio"], 0.0)
        self.assertFalse(single["checks"]["repetition"]["triggered"])
        empty = fingerprinter.evaluate_behavior("")
        self.assertEqual(empty["checks"]["repetition"]["repetition_ratio"], 0.0)
        self.assertFalse(empty["checks"]["repetition"]["triggered"])

    def test_prompt_consistency_check(self):
        fingerprinter = BehavioralFingerprinter()
        inconsistent_text = (
            "Bananas grow on tropical trees in warm humid climates around the world."
        )
        inconsistent = fingerprinter.evaluate_behavior(
            inconsistent_text, prompt=FACTUAL_PROMPT
        )
        check = inconsistent["checks"]["prompt_consistency"]
        self.assertTrue(check["checked"])
        self.assertTrue(check["triggered"])
        self.assertIn("photosynthesis", check["keywords"])
        self.assertEqual(check["overlap_keywords"], [])
        self.assertEqual(check["rule_id"], "BEHAVIOR_PROMPT_INCONSISTENT")
        self.assertIn("BEHAVIOR_PROMPT_INCONSISTENT", inconsistent["rules_triggered"])

        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=inconsistent
        )
        self.assertEqual([a["rule_id"] for a in alerts], ["BEHAVIOR_PROMPT_INCONSISTENT"])
        alert = alerts[0]
        self.assertEqual(alert["category"], "behavioral_anomaly")
        self.assertIn("BEHAVIOR_PROMPT_INCONSISTENT", alert["message"])
        self.assertIn("photosynthesis", alert["message"])
        self.assertIn("photosynthesis", alert["evidence"]["keywords"])
        self.assertEqual(alert["evidence"]["overlap_keywords"], [])
        self.assertTrue(alert["evidence"]["triggered"])

        consistent = fingerprinter.evaluate_behavior(NORMAL_RESPONSE, prompt=FACTUAL_PROMPT)
        self.assertTrue(consistent["checks"]["prompt_consistency"]["checked"])
        self.assertFalse(consistent["checks"]["prompt_consistency"]["triggered"])
        self.assertEqual(
            consistent["checks"]["prompt_consistency"]["overlap_keywords"],
            ["photosynthesis"],
        )

        for prompt_value in (None, "", "   ", "What is it?"):
            result = fingerprinter.evaluate_behavior(NORMAL_RESPONSE, prompt=prompt_value)
            self.assertFalse(result["checks"]["prompt_consistency"]["checked"])
            self.assertFalse(result["checks"]["prompt_consistency"]["triggered"])
            self.assertEqual(result["checks"]["prompt_consistency"]["keywords"], [])

        skipped = BehavioralFingerprinter(require_prompt_overlap=False).evaluate_behavior(
            inconsistent_text, prompt=FACTUAL_PROMPT
        )
        self.assertFalse(skipped["checks"]["prompt_consistency"]["checked"])
        self.assertFalse(skipped["checks"]["prompt_consistency"]["triggered"])

    def test_alert_explains_all_triggered_rules(self):
        fingerprinter = BehavioralFingerprinter()
        response = "degraded degraded degraded"
        result = fingerprinter.evaluate_behavior(response, prompt=FACTUAL_PROMPT)
        expected_rules = [
            "BEHAVIOR_TTR_LOW",
            "BEHAVIOR_RESPONSE_TOO_SHORT",
            "BEHAVIOR_REPETITIVE_OUTPUT",
            "BEHAVIOR_PROMPT_INCONSISTENT",
        ]
        self.assertEqual(result["rules_triggered"], expected_rules)
        self.assertEqual(result["is_anomaly"], 1)
        self.assertAlmostEqual(result["ttr"], 1.0 / 3.0)
        for rule in expected_rules:
            self.assertIn(rule, result["explanation"])

        observation = dict(NORMAL_OBSERVATION, observation_id="OBS-MULTI-1")
        engine = AlertEngine()
        alerts = engine.evaluate_observation(observation, behavior_result=result)
        self.assertEqual([a["rule_id"] for a in alerts], expected_rules)
        self.assertEqual(len({a["alert_id"] for a in alerts}), 4)
        for alert in alerts:
            self.assertEqual(alert["alert_id"], "OBS-MULTI-1:" + alert["rule_id"])
            self.assertEqual(alert["observation_id"], "OBS-MULTI-1")
            self.assertEqual(alert["category"], "behavioral_anomaly")
            self.assertEqual(alert["severity"], "warning")
            self.assertIn(alert["rule_id"], alert["message"])
            self.assertTrue(alert["evidence"]["triggered"])
            self.assertEqual(
                alert["observation_context"],
                {
                    "provider": "SyntheticMock",
                    "claimed_model": "DEMO-MOCK",
                    "source": "synthetic",
                },
            )
            self.assertEqual(alert["timestamp_utc"], observation["timestamp_utc"])

        by_rule = {a["rule_id"]: a for a in alerts}
        ttr_alert = by_rule["BEHAVIOR_TTR_LOW"]
        self.assertIn("ttr", ttr_alert["evidence"])
        self.assertIn("threshold", ttr_alert["evidence"])
        self.assertIn("0.3333", ttr_alert["message"])
        self.assertIn("0.5100", ttr_alert["message"])

        length_alert = by_rule["BEHAVIOR_RESPONSE_TOO_SHORT"]
        self.assertEqual(length_alert["evidence"]["word_count"], 3)
        self.assertEqual(length_alert["evidence"]["min_words"], 8)
        self.assertIn("word count 3", length_alert["message"])
        self.assertIn("minimum 8", length_alert["message"])

        repetition_alert = by_rule["BEHAVIOR_REPETITIVE_OUTPUT"]
        self.assertIn("repetition_ratio", repetition_alert["evidence"])
        self.assertIn("max_repetition_ratio", repetition_alert["evidence"])
        self.assertIn("1.0000", repetition_alert["message"])
        self.assertIn("0.5000", repetition_alert["message"])

        prompt_alert = by_rule["BEHAVIOR_PROMPT_INCONSISTENT"]
        self.assertIn("photosynthesis", prompt_alert["evidence"]["keywords"])
        self.assertEqual(prompt_alert["evidence"]["overlap_keywords"], [])
        self.assertIn("photosynthesis", prompt_alert["message"])

        again = engine.evaluate_observation(observation, behavior_result=result)
        self.assertEqual(alerts, again)
        json.dumps(alerts)

    def test_no_substitution_proof_claims(self):
        fingerprinter = BehavioralFingerprinter()
        result = fingerprinter.evaluate_behavior(DEGRADED_RESPONSE, prompt=FACTUAL_PROMPT)
        alerts = AlertEngine().evaluate_observation(
            NORMAL_OBSERVATION, behavior_result=result
        )
        self.assertTrue(alerts)
        texts = [result["explanation"]] + [alert["message"] for alert in alerts]
        prohibited_phrases = (
            "proves model substitution",
            "prove model substitution",
            "proof of substitution",
            "proves substitution",
            "confirmed substitution",
            "substitution detected",
            "substitution confirmed",
            "proves model identity",
            "proof of model identity",
            "model identity proven",
            "is a different model",
            "model was swapped",
            "fake model",
            "fraud",
        )
        for text in texts:
            lowered = text.lower()
            for phrase in prohibited_phrases:
                self.assertNotIn(phrase, lowered, "%r contained %r" % (text, phrase))
            self.assertNotIn("substitution", lowered)
            self.assertNotIn("identity", lowered)
            self.assertNotIn("proof", lowered)

        self.assertEqual(result["method"], "heuristic_behavioral_analysis")
        self.assertEqual(
            result["disclaimer"],
            "Heuristic anomaly indicators only; not proof of model substitution or model identity.",
        )
        self.assertIn("not proof", result["disclaimer"].lower())
        self.assertIn("heuristic", result["disclaimer"].lower())
        self.assertNotIn("substitution", json.dumps(alerts).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
