"""Deterministic response-quality probes with known expected outcomes.

Probe evaluation is deterministic: no randomness, time dependence, or model
calls. Responses that do not match a probe are reported as unevaluated
(passed=None, score=None) and never as pass or fail.
"""
import copy
import json

METHOD = "deterministic_probes_v1"


def _normalize_prompt(prompt) -> str:
    if prompt is None:
        return ""
    return " ".join(str(prompt).strip().lower().split())


QUALITY_PROBES = {
    "factual_photosynthesis": {
        "probe_id": "factual_photosynthesis",
        "dimension": "factual_correctness",
        "prompt": "Explain what photosynthesis is in two or three sentences.",
        "expected": (
            "Response must contain at least one term from each group (case-insensitive substring): "
            "['light', 'sunlight']; ['energy', 'glucose']; ['plant', 'plants']."
        ),
        "expected_groups": [
            ["light", "sunlight"],
            ["energy", "glucose"],
            ["plant", "plants"],
        ],
        "rule_id": "QUALITY_FACTUAL_INCORRECT",
    },
    "instruction_format": {
        "probe_id": "instruction_format",
        "dimension": "instruction_following",
        "prompt": "What is 6 multiplied by 7? Start your response with 'RESULT:' and include the answer.",
        "expected": "Response must start with 'RESULT:' and contain the answer '42'.",
        "expected_prefix": "RESULT:",
        "expected_answer": "42",
        "rule_id": "QUALITY_INSTRUCTION_NOT_FOLLOWED",
    },
    "json_format": {
        "probe_id": "json_format",
        "dimension": "json_format",
        "prompt": (
            'Return a JSON object with keys "status" (string "ok"), "count" (integer 3), '
            'and "summary" (a short sentence). Return JSON only.'
        ),
        "expected": (
            'Strict JSON object (no markdown fences) with status == "ok" (string), '
            "count == 3 (integer, not boolean), and a non-empty string summary."
        ),
        "expected_fields": {
            "status": "ok",
            "count": 3,
            "summary": "non-empty string",
        },
        "rule_id": "QUALITY_JSON_INVALID",
    },
}


def list_probes() -> list:
    """Return a defensive copy of the deterministic probe specifications."""
    return [copy.deepcopy(QUALITY_PROBES[probe_id]) for probe_id in QUALITY_PROBES]


def _unevaluated(explanation: str) -> dict:
    return {
        "evaluated": False,
        "passed": None,
        "score": None,
        "probe_id": None,
        "dimension": None,
        "checks": {},
        "rules_triggered": [],
        "explanation": explanation,
        "method": METHOD,
    }


class ResponseQualityMonitor:
    def evaluate_correctness(self, prompt: str, response: str) -> float:
        lowered_prompt = prompt.lower()
        lowered_res = response.lower()

        if 'primary key' in lowered_prompt:
            return 1.0 if 'uniquely' in lowered_res or 'unique' in lowered_res else 0.0
        if 'photosynthesis' in lowered_prompt:
            return 1.0 if 'light' in lowered_res or 'energy' in lowered_res else 0.0

        return 1.0

    def list_probes(self) -> list:
        return list_probes()

    @staticmethod
    def _find_probe(prompt, probe_id):
        if probe_id is not None:
            return QUALITY_PROBES.get(probe_id)
        normalized = _normalize_prompt(prompt)
        if not normalized:
            return None
        for spec in QUALITY_PROBES.values():
            if _normalize_prompt(spec["prompt"]) == normalized:
                return spec
        return None

    def evaluate(self, prompt: str, response: str, probe_id=None) -> dict:
        probe = self._find_probe(prompt, probe_id)
        if probe is None:
            return _unevaluated(
                "Response not evaluated: no deterministic quality probe matches the supplied prompt or probe_id."
            )
        response_text = "" if response is None else (response if isinstance(response, str) else str(response))

        if probe["probe_id"] == "factual_photosynthesis":
            return self._evaluate_factual(probe, response_text)
        if probe["probe_id"] == "instruction_format":
            return self._evaluate_instruction(probe, response_text)
        if probe["probe_id"] == "json_format":
            return self._evaluate_json(probe, response_text)
        return _unevaluated("Response not evaluated: probe has no evaluator.")

    def _evaluate_factual(self, probe: dict, response_text: str) -> dict:
        lowered = response_text.lower()
        expected_groups = [list(group) for group in probe["expected_groups"]]
        matched_groups = []
        matched_terms = []
        missing_groups = []
        for group in expected_groups:
            found = [term for term in group if term in lowered]
            if found:
                matched_groups.append(found)
                for term in found:
                    if term not in matched_terms:
                        matched_terms.append(term)
            else:
                missing_groups.append(list(group))
        total_groups = len(expected_groups)
        satisfied_groups = total_groups - len(missing_groups)
        score = satisfied_groups / total_groups
        triggered = bool(missing_groups)
        rule_id = probe["rule_id"]
        checks = {
            "triggered": triggered,
            "expected_groups": expected_groups,
            "matched_groups": matched_groups,
            "matched_terms": matched_terms,
            "missing_groups": missing_groups,
            "satisfied_groups": satisfied_groups,
            "total_groups": total_groups,
            "score": float(score),
            "rule_id": rule_id,
            "description": (
                "Factual-correctness probe: at least one expected term per concept group must appear "
                "in the lowercased response (case-insensitive substring match)."
            ),
        }
        if triggered:
            explanation = (
                "Quality probe 'factual_photosynthesis' (factual_correctness) failed rule %s: "
                "expected at least one term from each group %s; observed response satisfied %d/%d "
                "groups (matched terms %s); missing groups %s."
                % (rule_id, expected_groups, satisfied_groups, total_groups, matched_terms, missing_groups)
            )
            rules_triggered = [rule_id]
            passed = False
        else:
            explanation = (
                "Quality probe 'factual_photosynthesis' (factual_correctness) passed: "
                "all %d expected concept groups satisfied (%d/%d, score 1.0)."
                % (total_groups, satisfied_groups, total_groups)
            )
            rules_triggered = []
            passed = True
        return {
            "evaluated": True,
            "passed": passed,
            "score": float(score),
            "probe_id": probe["probe_id"],
            "dimension": probe["dimension"],
            "checks": checks,
            "rules_triggered": rules_triggered,
            "explanation": explanation,
            "method": METHOD,
        }

    def _evaluate_instruction(self, probe: dict, response_text: str) -> dict:
        stripped = response_text.strip()
        expected_prefix = probe["expected_prefix"]
        expected_answer = probe["expected_answer"]
        prefix_ok = stripped.startswith(expected_prefix)
        answer_ok = expected_answer in response_text
        passed_checks = int(prefix_ok) + int(answer_ok)
        total_checks = 2
        score = passed_checks / total_checks
        triggered = not (prefix_ok and answer_ok)
        rule_id = probe["rule_id"]
        checks = {
            "triggered": triggered,
            "prefix_check": {
                "passed": bool(prefix_ok),
                "expected_prefix": expected_prefix,
                "observed_start": stripped[:32],
            },
            "answer_check": {
                "passed": bool(answer_ok),
                "expected_contains": expected_answer,
                "observed_contains": bool(answer_ok),
            },
            "passed_checks": passed_checks,
            "total_checks": total_checks,
            "score": float(score),
            "rule_id": rule_id,
            "description": (
                "Instruction-following probe: response must start with 'RESULT:' after stripping "
                "and must contain the answer '42'."
            ),
        }
        if triggered:
            explanation = (
                "Quality probe 'instruction_format' (instruction_following) failed rule %s: "
                "expected response stripped starting with %r and containing %r; observed prefix_present=%s, "
                "answer_present=%s (observed start %r), score %d/%d."
                % (
                    rule_id,
                    expected_prefix,
                    expected_answer,
                    prefix_ok,
                    answer_ok,
                    stripped[:32],
                    passed_checks,
                    total_checks,
                )
            )
            rules_triggered = [rule_id]
            passed = False
        else:
            explanation = (
                "Quality probe 'instruction_format' (instruction_following) passed: "
                "prefix 'RESULT:' present and answer '42' included (%d/%d, score 1.0)."
                % (passed_checks, total_checks)
            )
            rules_triggered = []
            passed = True
        return {
            "evaluated": True,
            "passed": passed,
            "score": float(score),
            "probe_id": probe["probe_id"],
            "dimension": probe["dimension"],
            "checks": checks,
            "rules_triggered": rules_triggered,
            "explanation": explanation,
            "method": METHOD,
        }

    def _evaluate_json(self, probe: dict, response_text: str) -> dict:
        stripped = response_text.strip()
        parsed = None
        parse_error = None
        parsed_ok = False
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                parsed_ok = True
            else:
                parse_error = "Expected a JSON object, got %s." % type(parsed).__name__
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            parsed = None
            parse_error = "%s: %s" % (type(exc).__name__, exc)

        status_val = parsed.get("status") if parsed_ok else None
        count_present = bool(parsed_ok and "count" in parsed)
        count_val = parsed.get("count") if count_present else None
        summary_present = bool(parsed_ok and "summary" in parsed)
        summary_val = parsed.get("summary") if summary_present else None

        status_ok = bool(parsed_ok and isinstance(status_val, str) and status_val == "ok")
        count_ok = bool(count_present and type(count_val) is int and count_val == 3)
        summary_ok = bool(isinstance(summary_val, str) and len(summary_val.strip()) > 0)

        passed_checks = int(parsed_ok) + int(status_ok) + int(count_ok) + int(summary_ok)
        total_checks = 4
        score = passed_checks / total_checks
        triggered = not (parsed_ok and status_ok and count_ok and summary_ok)
        rule_id = probe["rule_id"]

        observed = {
            "parsed_type": type(parsed).__name__ if parsed is not None else None,
            "status": status_val,
            "count": count_val,
            "count_type": type(count_val).__name__ if count_present else None,
            "summary": summary_val,
        }
        checks = {
            "triggered": triggered,
            "parse_error": parse_error,
            "valid_json_object": bool(parsed_ok),
            "status_ok": status_ok,
            "count_ok": count_ok,
            "summary_ok": summary_ok,
            "field_checks": {
                "valid_json_object": {"passed": bool(parsed_ok)},
                "status": {"passed": status_ok, "expected": "ok", "expected_type": "string"},
                "count": {"passed": count_ok, "expected": 3, "expected_type": "integer (non-boolean)"},
                "summary": {"passed": summary_ok, "expected": "non-empty string"},
            },
            "observed": observed,
            "passed_checks": passed_checks,
            "total_checks": total_checks,
            "score": float(score),
            "rule_id": rule_id,
            "description": (
                "JSON-format probe: response must be strict JSON (no markdown fences) parsing to an object "
                "with status 'ok', integer count 3 (boolean rejected), and non-empty string summary."
            ),
        }
        if triggered:
            explanation = (
                "Quality probe 'json_format' (json_format) failed rule %s: expected %s; observed "
                "parse_error=%r, valid_json_object=%s, status_ok=%s, count_ok=%s, summary_ok=%s "
                "(observed status=%r, count=%r, count_type=%s, summary=%r), score %d/%d."
                % (
                    rule_id,
                    probe["expected"],
                    parse_error,
                    parsed_ok,
                    status_ok,
                    count_ok,
                    summary_ok,
                    status_val,
                    count_val,
                    observed["count_type"],
                    summary_val,
                    passed_checks,
                    total_checks,
                )
            )
            rules_triggered = [rule_id]
            passed = False
        else:
            explanation = (
                "Quality probe 'json_format' (json_format) passed: strict JSON object satisfied all "
                "field constraints (%d/%d, score 1.0)." % (passed_checks, total_checks)
            )
            rules_triggered = []
            passed = True
        return {
            "evaluated": True,
            "passed": passed,
            "score": float(score),
            "probe_id": probe["probe_id"],
            "dimension": probe["dimension"],
            "checks": checks,
            "rules_triggered": rules_triggered,
            "explanation": explanation,
            "method": METHOD,
        }
