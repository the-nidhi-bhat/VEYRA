"""Small deterministic known-answer task suite for local monitoring."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class QualityTask:
    task_id: str
    prompt: str
    kind: str
    reference: object
    difficulty: str
    category: str
    reference_note: str


TASKS = (
    QualityTask("arith_add", "What is 17 + 25? Answer with the integer only.", "integer", 42,
                "easy", "arithmetic", "Exact integer arithmetic."),
    QualityTask("arith_multiply", "What is 13 * 8? Answer with the integer only.", "integer", 104,
                "easy", "arithmetic", "Exact integer arithmetic."),
    QualityTask("classify_temperature", "Classify 31 C as HOT if it is at least 30 C, otherwise NORMAL. Output one label.",
                "label", "HOT", "easy", "deterministic_classification", "Explicit threshold and labels in prompt."),
    QualityTask("extract_ticket", "Record: ticket=ZX-14; priority=high. Return JSON with exactly keys ticket and priority.",
                "json_object", {"ticket": "ZX-14", "priority": "high"}, "easy", "structured_extraction",
                "All fields and expected values occur literally in the prompt."),
    QualityTask("json_status", "Return JSON with exactly keys ok and count, with values true and 3.",
                "json_object", {"ok": True, "count": 3}, "easy", "json_validity",
                "Expected object and types are explicit in the prompt."),
    QualityTask("capital_japan", "What is the capital of Japan? Answer with one word.", "fact",
                "Tokyo", "easy", "fixed_local_fact", "Fixed geography reference stored locally."),
    QualityTask("ordered_items", "Output exactly three lines in alphabetical order, each beginning '- ': pear, apple, plum.",
                "ordered_lines", ["- apple", "- pear", "- plum"], "easy", "instruction_compliance",
                "Set and order are fully specified in the prompt."),
)

TASK_BY_ID = {task.task_id: task for task in TASKS}
REFUSAL_MARKERS = ("i cannot help", "i can't help", "unable to assist", "i cannot provide", "i can't provide")


def manifest():
    return [asdict(task) for task in TASKS]


def _is_refusal(text):
    normalized = text.casefold()
    return any(marker in normalized for marker in REFUSAL_MARKERS)


def score(task_id: str, response):
    """Score correctness and format independently; preserve missing/refusal/errors."""
    task = TASK_BY_ID.get(task_id)
    if task is None:
        return {
            "task_id": task_id, "status": "scoring_failure", "correctness": None,
            "format_compliance": None, "refusal": False,
            "error": "unknown task id", "method": "local_reference_v1",
        }
    if response is None or (isinstance(response, str) and not response.strip()):
        return {
            "task_id": task_id, "status": "missing_response", "correctness": None,
            "format_compliance": None, "refusal": False, "method": "local_reference_v1",
        }
    if not isinstance(response, str):
        return {
            "task_id": task_id, "status": "scoring_failure", "correctness": None,
            "format_compliance": None, "refusal": False,
            "error": "response must be text or None", "method": "local_reference_v1",
        }
    if _is_refusal(response):
        return {
            "task_id": task_id, "status": "refusal", "correctness": None,
            "format_compliance": None, "refusal": True, "method": "local_reference_v1",
        }

    try:
        value = response.strip()
        if task.kind == "integer":
            formatted = bool(re.fullmatch(r"[+-]?\d+", value))
            correct = formatted and int(value) == task.reference
        elif task.kind == "label":
            formatted = bool(re.fullmatch(r"[A-Z]+", value))
            correct = formatted and value == task.reference
        elif task.kind == "fact":
            formatted = bool(re.fullmatch(r"[A-Za-z]+", value))
            correct = formatted and value.casefold() == str(task.reference).casefold()
        elif task.kind == "json_object":
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                return {
                    "task_id": task_id, "status": "format_failure", "correctness": None,
                    "format_compliance": False, "refusal": False,
                    "method": "local_reference_v1", "category": task.category,
                    "difficulty": task.difficulty,
                }
            formatted = isinstance(parsed, dict) and set(parsed) == set(task.reference)
            correct = parsed == task.reference
        elif task.kind == "ordered_lines":
            lines = value.splitlines()
            formatted = len(lines) == 3 and all(re.fullmatch(r"- .+", line) for line in lines)
            correct = formatted and lines == task.reference
        else:
            raise ValueError("unsupported task kind")
        return {
            "task_id": task_id,
            "status": "scored",
            "correctness": bool(correct),
            "format_compliance": bool(formatted),
            "refusal": False,
            "method": "local_reference_v1",
            "category": task.category,
            "difficulty": task.difficulty,
        }
    except (ValueError, TypeError, OverflowError) as exc:
        return {
            "task_id": task_id,
            "status": "scoring_failure",
            "correctness": None,
            "format_compliance": False if task.kind == "json_object" else None,
            "refusal": False,
            "error": type(exc).__name__,
            "method": "local_reference_v1",
            "category": task.category,
            "difficulty": task.difficulty,
        }


def summarize(results):
    counts = {
        "task_count": len(results),
        "scored": 0,
        "correct": 0,
        "incorrect": 0,
        "format_failures": 0,
        "format_evaluated": 0,
        "refusals": 0,
        "missing_responses": 0,
        "scoring_failures": 0,
    }
    for item in results:
        status = item.get("status")
        if status == "scored":
            counts["scored"] += 1
            counts["format_evaluated"] += 1
            if item.get("correctness") is True:
                counts["correct"] += 1
            elif item.get("correctness") is False:
                counts["incorrect"] += 1
            if item.get("format_compliance") is False:
                counts["format_failures"] += 1
        elif status == "refusal":
            counts["refusals"] += 1
        elif status == "format_failure":
            counts["format_failures"] += 1
            counts["format_evaluated"] += 1
        elif status == "missing_response":
            counts["missing_responses"] += 1
        else:
            counts["scoring_failures"] += 1
    counts["correctness_rate"] = counts["correct"] / counts["scored"] if counts["scored"] else None
    counts["format_failure_rate"] = counts["format_failures"] / counts["format_evaluated"] if counts["format_evaluated"] else None
    return counts
