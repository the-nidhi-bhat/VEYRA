import unittest

from alert_engine import AlertEngine
from quality_monitor import QUALITY_PROBES, ResponseQualityMonitor, list_probes

FACTUAL_PROMPT = "Explain what photosynthesis is in two or three sentences."
FACTUAL_PASS = (
    "Photosynthesis is the process by which plants convert light energy from "
    "sunlight into chemical energy stored as glucose."
)
INSTRUCTION_PROMPT = (
    "What is 6 multiplied by 7? Start your response with 'RESULT:' and include the answer."
)
INSTRUCTION_PASS = "RESULT: 6 multiplied by 7 = 42"
JSON_PROMPT = (
    'Return a JSON object with keys "status" (string "ok"), "count" (integer 3), '
    'and "summary" (a short sentence). Return JSON only.'
)
JSON_PASS = '{"status": "ok", "count": 3, "summary": "Six times seven equals forty-two."}'
OBSERVATION = {
    "observation_id": "OBS-QUALITY-1",
    "provider": "SyntheticMock",
    "claimed_model": "DEMO-MOCK",
    "source": "synthetic",
    "timestamp_utc": "2026-12-24T00:00:00+00:00",
}


class QualityMonitorTests(unittest.TestCase):
    def test_normal_response_passes_probes(self):
        monitor = ResponseQualityMonitor()
        answers = {
            "factual_photosynthesis": (FACTUAL_PROMPT, FACTUAL_PASS),
            "instruction_format": (INSTRUCTION_PROMPT, INSTRUCTION_PASS),
            "json_format": (JSON_PROMPT, JSON_PASS),
        }
        engine = AlertEngine()
        for probe_id, spec in QUALITY_PROBES.items():
            prompt, answer = answers[probe_id]
            result = monitor.evaluate(prompt, answer)
            self.assertTrue(result["evaluated"], probe_id)
            self.assertIs(result["passed"], True, probe_id)
            self.assertEqual(result["score"], 1.0, probe_id)
            self.assertEqual(result["probe_id"], probe_id)
            self.assertEqual(result["dimension"], spec["dimension"])
            self.assertEqual(result["rules_triggered"], [])
            self.assertEqual(result["method"], "deterministic_probes_v1")
            self.assertFalse(result["checks"]["triggered"])
            alerts = engine.evaluate_observation(OBSERVATION, quality_result=result)
            self.assertEqual(alerts, [], probe_id)

        explicit = monitor.evaluate(
            "An unrelated prompt", FACTUAL_PASS, probe_id="factual_photosynthesis"
        )
        self.assertTrue(explicit["evaluated"])
        self.assertIs(explicit["passed"], True)
        self.assertEqual(explicit["probe_id"], "factual_photosynthesis")

        messy_prompt = "  explain   WHAT Photosynthesis IS in TWO or three sentences.  "
        normalized = monitor.evaluate(messy_prompt, FACTUAL_PASS)
        self.assertTrue(normalized["evaluated"])
        self.assertEqual(normalized["probe_id"], "factual_photosynthesis")
        self.assertIs(normalized["passed"], True)

        # Legacy keyword probe remains backward compatible.
        self.assertEqual(monitor.evaluate_correctness("Photosynthesis", "Plants use light."), 1.0)
        self.assertEqual(monitor.evaluate_correctness("Photosynthesis", "Nothing relevant."), 0.0)
        self.assertEqual(
            monitor.evaluate_correctness("Explain the primary key", "A uniquely identifying column."),
            1.0,
        )
        self.assertEqual(
            monitor.evaluate_correctness("Explain the primary key", "No such term."),
            0.0,
        )
        self.assertEqual(monitor.evaluate_correctness("Unrelated prompt", "Anything."), 1.0)

    def test_factual_correctness_failure_alert(self):
        monitor = ResponseQualityMonitor()
        wrong_text = "Bananas grow on tropical trees in warm climates around the world."
        result = monitor.evaluate(FACTUAL_PROMPT, wrong_text)
        self.assertTrue(result["evaluated"])
        self.assertIs(result["passed"], False)
        self.assertEqual(result["score"], 0.0)
        self.assertEqual(result["probe_id"], "factual_photosynthesis")
        self.assertEqual(result["dimension"], "factual_correctness")
        self.assertEqual(result["rules_triggered"], ["QUALITY_FACTUAL_INCORRECT"])

        checks = result["checks"]
        expected_groups = [
            ["light", "sunlight"],
            ["energy", "glucose"],
            ["plant", "plants"],
        ]
        self.assertEqual(checks["expected_groups"], expected_groups)
        self.assertEqual(checks["missing_groups"], expected_groups)
        self.assertEqual(checks["matched_groups"], [])
        self.assertEqual(checks["matched_terms"], [])
        self.assertEqual(checks["satisfied_groups"], 0)
        self.assertEqual(checks["total_groups"], 3)
        self.assertEqual(checks["rule_id"], "QUALITY_FACTUAL_INCORRECT")
        self.assertIn("QUALITY_FACTUAL_INCORRECT", result["explanation"])
        self.assertIn("factual_photosynthesis", result["explanation"])

        alerts = AlertEngine().evaluate_observation(OBSERVATION, quality_result=result)
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual(alert["category"], "quality_degradation")
        self.assertEqual(alert["rule_id"], "QUALITY_FACTUAL_INCORRECT")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["observation_id"], "OBS-QUALITY-1")
        self.assertEqual(alert["evidence"]["probe_id"], "factual_photosynthesis")
        self.assertEqual(alert["evidence"]["dimension"], "factual_correctness")
        self.assertEqual(alert["evidence"]["score"], 0.0)
        self.assertEqual(alert["evidence"]["checks"], checks)
        self.assertEqual(alert["evidence"]["explanation"], result["explanation"])
        self.assertIn("QUALITY_FACTUAL_INCORRECT", alert["message"])
        self.assertIn("factual_photosynthesis", alert["message"])
        self.assertIn("light", alert["message"])
        self.assertIn("observed", alert["message"])

        partial = monitor.evaluate(FACTUAL_PROMPT, "Plants use light to make food.")
        self.assertIs(partial["passed"], False)
        self.assertAlmostEqual(partial["score"], 2.0 / 3.0)
        self.assertEqual(partial["checks"]["missing_groups"], [["energy", "glucose"]])
        self.assertEqual(partial["checks"]["matched_terms"], ["light", "plant", "plants"])
        partial_alerts = AlertEngine().evaluate_observation(
            OBSERVATION, quality_result=partial
        )
        self.assertEqual(len(partial_alerts), 1)
        self.assertIn("QUALITY_FACTUAL_INCORRECT", partial_alerts[0]["message"])
        self.assertIn("satisfied 2/3", partial_alerts[0]["message"])

    def test_instruction_following_failure_alert(self):
        monitor = ResponseQualityMonitor()
        table = [
            ("The answer is 42.", False, True, 0.5),
            ("RESULT: 6 multiplied by 7 = 40", True, False, 0.5),
            ("40", False, False, 0.0),
        ]
        engine = AlertEngine()
        for response_text, prefix_expected, answer_expected, expected_score in table:
            result = monitor.evaluate(INSTRUCTION_PROMPT, response_text)
            self.assertTrue(result["evaluated"])
            self.assertIs(result["passed"], False)
            self.assertEqual(result["score"], expected_score)
            self.assertEqual(result["probe_id"], "instruction_format")
            self.assertEqual(result["dimension"], "instruction_following")
            self.assertEqual(result["rules_triggered"], ["QUALITY_INSTRUCTION_NOT_FOLLOWED"])
            checks = result["checks"]
            self.assertEqual(checks["prefix_check"]["passed"], prefix_expected)
            self.assertEqual(checks["answer_check"]["passed"], answer_expected)
            self.assertEqual(checks["total_checks"], 2)
            self.assertEqual(checks["rule_id"], "QUALITY_INSTRUCTION_NOT_FOLLOWED")
            self.assertIn("RESULT:", result["explanation"])
            self.assertIn("42", result["explanation"])
            self.assertIn("QUALITY_INSTRUCTION_NOT_FOLLOWED", result["explanation"])

            alerts = engine.evaluate_observation(OBSERVATION, quality_result=result)
            self.assertEqual(len(alerts), 1)
            alert = alerts[0]
            self.assertEqual(alert["category"], "quality_degradation")
            self.assertEqual(alert["rule_id"], "QUALITY_INSTRUCTION_NOT_FOLLOWED")
            self.assertEqual(alert["evidence"]["probe_id"], "instruction_format")
            self.assertEqual(alert["evidence"]["dimension"], "instruction_following")
            self.assertEqual(alert["evidence"]["score"], expected_score)
            self.assertEqual(alert["evidence"]["checks"], checks)
            self.assertIn("QUALITY_INSTRUCTION_NOT_FOLLOWED", alert["message"])
            self.assertIn("instruction_format", alert["message"])
            self.assertIn("RESULT:", alert["message"])
            self.assertIn("42", alert["message"])
            self.assertIn("observed", alert["message"])

    def test_json_format_failure_alert(self):
        monitor = ResponseQualityMonitor()
        engine = AlertEngine()

        fenced = '```json\n{"status": "ok", "count": 3, "summary": "fine"}\n```'
        fenced_result = monitor.evaluate(JSON_PROMPT, fenced)
        self.assertTrue(fenced_result["evaluated"])
        self.assertIs(fenced_result["passed"], False)
        self.assertEqual(fenced_result["score"], 0.0)
        self.assertEqual(fenced_result["rules_triggered"], ["QUALITY_JSON_INVALID"])
        fenced_checks = fenced_result["checks"]
        self.assertIsInstance(fenced_checks["parse_error"], str)
        self.assertTrue(fenced_checks["parse_error"])
        self.assertFalse(fenced_checks["valid_json_object"])
        self.assertFalse(fenced_checks["status_ok"])
        self.assertFalse(fenced_checks["count_ok"])
        self.assertFalse(fenced_checks["summary_ok"])
        for field in ("valid_json_object", "status", "count", "summary"):
            self.assertFalse(fenced_checks["field_checks"][field]["passed"], field)

        fenced_alerts = engine.evaluate_observation(
            OBSERVATION, quality_result=fenced_result
        )
        self.assertEqual(len(fenced_alerts), 1)
        alert = fenced_alerts[0]
        self.assertEqual(alert["category"], "quality_degradation")
        self.assertEqual(alert["rule_id"], "QUALITY_JSON_INVALID")
        self.assertEqual(alert["evidence"]["probe_id"], "json_format")
        self.assertEqual(alert["evidence"]["dimension"], "json_format")
        self.assertEqual(alert["evidence"]["score"], 0.0)
        self.assertEqual(alert["evidence"]["checks"], fenced_checks)
        self.assertEqual(
            alert["evidence"]["checks"]["parse_error"], fenced_checks["parse_error"]
        )
        self.assertIn("QUALITY_JSON_INVALID", alert["message"])
        self.assertIn("json_format", alert["message"])
        self.assertIn("parse_error", alert["message"])
        self.assertIn("observed", alert["message"])

        boolean_count = '{"status": "ok", "count": true, "summary": "fine"}'
        bool_result = monitor.evaluate(JSON_PROMPT, boolean_count)
        self.assertIs(bool_result["passed"], False)
        self.assertEqual(bool_result["score"], 0.75)
        self.assertIsNone(bool_result["checks"]["parse_error"])
        self.assertTrue(bool_result["checks"]["valid_json_object"])
        self.assertTrue(bool_result["checks"]["status_ok"])
        self.assertFalse(bool_result["checks"]["count_ok"])
        self.assertTrue(bool_result["checks"]["summary_ok"])
        self.assertFalse(bool_result["checks"]["field_checks"]["count"]["passed"])
        bool_alerts = engine.evaluate_observation(OBSERVATION, quality_result=bool_result)
        self.assertEqual(len(bool_alerts), 1)
        self.assertEqual(bool_alerts[0]["rule_id"], "QUALITY_JSON_INVALID")
        self.assertIn("count_ok=False", bool_alerts[0]["message"])
        self.assertEqual(bool_alerts[0]["evidence"]["score"], 0.75)

        wrong_fields = '{"status": "error", "count": "3", "summary": ""}'
        wrong_result = monitor.evaluate(JSON_PROMPT, wrong_fields)
        self.assertIs(wrong_result["passed"], False)
        self.assertEqual(wrong_result["score"], 0.25)
        self.assertTrue(wrong_result["checks"]["valid_json_object"])
        self.assertFalse(wrong_result["checks"]["status_ok"])
        self.assertFalse(wrong_result["checks"]["count_ok"])
        self.assertFalse(wrong_result["checks"]["summary_ok"])
        self.assertFalse(wrong_result["checks"]["field_checks"]["status"]["passed"])
        self.assertFalse(wrong_result["checks"]["field_checks"]["count"]["passed"])
        self.assertFalse(wrong_result["checks"]["field_checks"]["summary"]["passed"])

    def test_probes_deterministic_known_expected_outcomes(self):
        expected = {
            "factual_photosynthesis": (
                "factual_correctness",
                "Explain what photosynthesis is in two or three sentences.",
                "QUALITY_FACTUAL_INCORRECT",
            ),
            "instruction_format": (
                "instruction_following",
                "What is 6 multiplied by 7? Start your response with 'RESULT:' and include the answer.",
                "QUALITY_INSTRUCTION_NOT_FOLLOWED",
            ),
            "json_format": (
                "json_format",
                'Return a JSON object with keys "status" (string "ok"), "count" (integer 3), '
                'and "summary" (a short sentence). Return JSON only.',
                "QUALITY_JSON_INVALID",
            ),
        }
        self.assertEqual(set(QUALITY_PROBES.keys()), set(expected.keys()))
        for probe_id, (dimension, prompt, rule_id) in expected.items():
            spec = QUALITY_PROBES[probe_id]
            self.assertEqual(spec["probe_id"], probe_id)
            self.assertEqual(spec["dimension"], dimension)
            self.assertEqual(spec["prompt"], prompt)
            self.assertEqual(spec["rule_id"], rule_id)
            self.assertTrue(spec["expected"])

        probes = list_probes()
        self.assertEqual(len(probes), 3)
        self.assertEqual(
            [probe["probe_id"] for probe in probes],
            ["factual_photosynthesis", "instruction_format", "json_format"],
        )
        probes[0]["prompt"] = "mutated"
        self.assertNotEqual(QUALITY_PROBES["factual_photosynthesis"]["prompt"], "mutated")
        self.assertEqual(
            ResponseQualityMonitor().list_probes()[0]["probe_id"],
            "factual_photosynthesis",
        )

        monitor = ResponseQualityMonitor()
        cases = [
            (
                "factual_photosynthesis",
                FACTUAL_PROMPT,
                FACTUAL_PASS,
                True,
                1.0,
                [],
            ),
            (
                "factual_photosynthesis",
                FACTUAL_PROMPT,
                "Nothing relevant here at all.",
                False,
                0.0,
                ["QUALITY_FACTUAL_INCORRECT"],
            ),
            (
                "instruction_format",
                INSTRUCTION_PROMPT,
                INSTRUCTION_PASS,
                True,
                1.0,
                [],
            ),
            (
                "instruction_format",
                INSTRUCTION_PROMPT,
                "The answer is 42.",
                False,
                0.5,
                ["QUALITY_INSTRUCTION_NOT_FOLLOWED"],
            ),
            ("json_format", JSON_PROMPT, JSON_PASS, True, 1.0, []),
            (
                "json_format",
                JSON_PROMPT,
                '{"status": "ok", "count": true, "summary": "x"}',
                False,
                0.75,
                ["QUALITY_JSON_INVALID"],
            ),
        ]
        for probe_id, prompt, response_text, expected_passed, expected_score, expected_rules in cases:
            first = monitor.evaluate(prompt, response_text)
            second = monitor.evaluate(prompt, response_text)
            self.assertEqual(first, second, probe_id)
            self.assertEqual(first["probe_id"], probe_id)
            self.assertIs(first["passed"], expected_passed)
            self.assertEqual(first["score"], expected_score)
            self.assertEqual(first["rules_triggered"], expected_rules)
            self.assertEqual(first["method"], "deterministic_probes_v1")
            self.assertEqual(
                first, monitor.evaluate(prompt, response_text, probe_id=probe_id)
            )

    def test_unevaluated_distinguished(self):
        monitor = ResponseQualityMonitor()
        result = monitor.evaluate(
            "Tell me a joke about cats.",
            "Why did the cat cross the road? To get to the other side.",
        )
        self.assertIs(result["evaluated"], False)
        self.assertIsNone(result["passed"])
        self.assertIsNone(result["score"])
        self.assertIsNone(result["probe_id"])
        self.assertIsNone(result["dimension"])
        self.assertEqual(result["checks"], {})
        self.assertEqual(result["rules_triggered"], [])
        self.assertEqual(result["method"], "deterministic_probes_v1")
        self.assertIn("not evaluated", result["explanation"].lower())
        self.assertIsNot(result["passed"], True)
        self.assertIsNot(result["passed"], False)

        engine = AlertEngine()
        self.assertEqual(
            engine.evaluate_observation(OBSERVATION, quality_result=result), []
        )
        mixed_alerts = engine.evaluate_observation(
            OBSERVATION,
            quality_result=result,
            provider_error={"kind": "timeout", "message": "Request timed out"},
        )
        self.assertEqual(
            [alert["category"] for alert in mixed_alerts], ["provider_error"]
        )

        unknown_probe = monitor.evaluate(
            "Some prompt", "Some response", probe_id="unknown_probe"
        )
        self.assertIs(unknown_probe["evaluated"], False)
        self.assertIsNone(unknown_probe["passed"])
        self.assertIsNone(unknown_probe["score"])
        self.assertEqual(unknown_probe["rules_triggered"], [])
        self.assertEqual(
            engine.evaluate_observation(OBSERVATION, quality_result=unknown_probe), []
        )

        empty_prompt = monitor.evaluate("", "Anything at all.")
        self.assertIs(empty_prompt["evaluated"], False)
        self.assertIsNone(empty_prompt["passed"])

        explicit = monitor.evaluate(
            "A different prompt", FACTUAL_PASS, probe_id="factual_photosynthesis"
        )
        self.assertTrue(explicit["evaluated"])
        self.assertIs(explicit["passed"], True)
        self.assertEqual(explicit["probe_id"], "factual_photosynthesis")


if __name__ == "__main__":
    unittest.main(verbosity=2)
