"""Extract non-text feature observations from the local Experiment 010 run.

Raw model responses stay in the ignored local checkpoint. The published CSV
contains only pair identifiers, ground-truth labels, and derived numeric
features, which is sufficient to reproduce the statistical summaries.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
from collections import Counter
from html import escape
from pathlib import Path

try:  # package import under unittest, or direct-file invocation from PowerShell
    from .detector_diagnostics import analyze, confusion
except ImportError:
    from detector_diagnostics import analyze, confusion


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(ROOT))
from fingerprinting import BehavioralFingerprinter
from experiment_010.run_experiment import PROMPTS
DEFAULT_PROGRESS = ROOT / "experiment_010" / "benchmark_progress.json"
DEFAULT_RESULTS = ROOT / "experiment_010" / "benchmark_results.json"
FEATURE_CSV = HERE / "feature_observations.csv"
RESULTS_JSON = HERE / "results.json"
PLOT_SVG = HERE / "signal_distributions.svg"
BOOTSTRAP_REPLICATES = 5000
BOOTSTRAP_SEED = 101010
REFUSAL_MARKERS = ("i cannot", "i can't", "cannot help", "can't help", "unable to assist", "as an ai")
UNCERTAINTY_MARKERS = ("i'm not sure", "uncertain", "possibly", "perhaps", "likely", "might", "may be")

FEATURE_NAMES = (
    "js",
    "lexical_length_delta",
    "character_delta",
    "word_count_delta",
    "lexical_diversity_delta",
    "repeat_word_rate_delta",
    "mean_word_length_delta",
    "punctuation_density_delta",
    "punctuation_mix_l1",
    "sentence_count_delta",
    "paragraph_count_delta",
    "line_count_delta",
    "bullet_line_delta",
    "numbered_line_delta",
    "markdown_line_delta",
    "bigram_repetition_delta",
    "refusal_marker_delta",
    "uncertainty_marker_delta",
    "baseline_behavior",
)
CSV_FIELDS = ("split", "scenario", "cluster", "truth", "seed", "seed_pair", "quantization") + FEATURE_NAMES
RESULTS_CSV = HERE / "results.csv"


def lexical_tokens(text: str):
    return re.findall(r"[\w']+|[^\w\s]", text.lower())


def word_tokens(text: str):
    return re.findall(r"[\w']+", text.casefold())


def js_distance(first: str, second: str):
    left = Counter(lexical_tokens(first))
    right = Counter(lexical_tokens(second))
    # Keep the KL summation order identical across hash seeds and argument order.
    keys = sorted(set(left) | set(right))
    left_total = sum(left.values()) or 1
    right_total = sum(right.values()) or 1
    p = {key: left[key] / left_total for key in keys}
    q = {key: right[key] / right_total for key in keys}
    middle = {key: (p[key] + q[key]) / 2 for key in keys}

    def kl(distribution):
        return sum(value * math.log(value / middle[key], 2)
                   for key, value in distribution.items() if value > 0)

    return math.sqrt(max(0.0, (kl(p) + kl(q)) / 2))


def lexical_length(text: str):
    return len(lexical_tokens(text))


def response_features(text: str):
    words = word_tokens(text)
    word_counts = Counter(words)
    unique = len(word_counts)
    bigrams = list(zip(words, words[1:]))
    bigram_counts = Counter(bigrams)
    punctuation = [char for char in text if not char.isalnum() and not char.isspace()]
    punctuation_categories = ".?!,:;()[]{}\"'`-"
    punctuation_counts = Counter(char for char in punctuation if char in punctuation_categories)
    punctuation_total = sum(punctuation_counts.values())
    lines = text.splitlines() or [text]
    nonempty_lines = [line for line in lines if line.strip()]
    bullet_lines = sum(bool(re.match(r"^\s*(?:[-*+]\s+|•\s+)", line)) for line in lines)
    numbered_lines = sum(bool(re.match(r"^\s*\d+[.)]\s+", line)) for line in lines)
    markdown_lines = sum(bool(re.search(r"^\s{0,3}(?:#{1,6}\s|```|>\s)|[`*_]{1,2}\S", line)) for line in lines)
    paragraphs = len([part for part in re.split(r"\n\s*\n", text.strip()) if part]) if text.strip() else 0
    lower = text.casefold()
    return {
        "character_count": len(text),
        "word_count": len(words),
        "lexical_diversity": unique / len(words) if words else 0.0,
        "repeat_word_rate": (len(words) - unique) / len(words) if words else 0.0,
        "mean_word_length": statistics.mean(map(len, words)) if words else 0.0,
        "punctuation_density": len(punctuation) / len(text) if text else 0.0,
        "punctuation_mix": [punctuation_counts[ch] / punctuation_total if punctuation_total else 0.0
                            for ch in punctuation_categories],
        "sentence_count": len(re.findall(r"[.!?]+", text)),
        "paragraph_count": paragraphs,
        "line_count": len(nonempty_lines),
        "bullet_line_count": bullet_lines,
        "numbered_line_count": numbered_lines,
        "markdown_line_count": markdown_lines,
        "bigram_repetition_rate": sum(max(0, count - 1) for count in bigram_counts.values()) / len(bigrams)
        if bigrams else 0.0,
        "refusal_marker_count": sum(lower.count(marker) for marker in REFUSAL_MARKERS),
        "uncertainty_marker_count": sum(lower.count(marker) for marker in UNCERTAINTY_MARKERS),
    }


def pair_features(first: str, second: str):
    a = response_features(first)
    b = response_features(second)
    result = {
        "js": js_distance(first, second),
        "lexical_length_delta": abs(lexical_length(first) - lexical_length(second)),
        "character_delta": abs(a["character_count"] - b["character_count"]),
        "word_count_delta": abs(a["word_count"] - b["word_count"]),
        "lexical_diversity_delta": abs(a["lexical_diversity"] - b["lexical_diversity"]),
        "repeat_word_rate_delta": abs(a["repeat_word_rate"] - b["repeat_word_rate"]),
        "mean_word_length_delta": abs(a["mean_word_length"] - b["mean_word_length"]),
        "punctuation_density_delta": abs(a["punctuation_density"] - b["punctuation_density"]),
        "punctuation_mix_l1": sum(abs(x - y) for x, y in zip(a["punctuation_mix"], b["punctuation_mix"])),
        "sentence_count_delta": abs(a["sentence_count"] - b["sentence_count"]),
        "paragraph_count_delta": abs(a["paragraph_count"] - b["paragraph_count"]),
        "line_count_delta": abs(a["line_count"] - b["line_count"]),
        "bullet_line_delta": abs(a["bullet_line_count"] - b["bullet_line_count"]),
        "numbered_line_delta": abs(a["numbered_line_count"] - b["numbered_line_count"]),
        "markdown_line_delta": abs(a["markdown_line_count"] - b["markdown_line_count"]),
        "bigram_repetition_delta": abs(a["bigram_repetition_rate"] - b["bigram_repetition_rate"]),
        "refusal_marker_delta": abs(a["refusal_marker_count"] - b["refusal_marker_count"]),
        "uncertainty_marker_delta": abs(a["uncertainty_marker_count"] - b["uncertainty_marker_count"]),
    }
    return result


def _outputs_for(progress, quantization, cluster):
    try:
        return progress["outputs"][quantization][str(cluster)]
    except (KeyError, TypeError):
        try:
            return progress["outputs"][quantization][cluster]
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Missing output for {quantization} cluster {cluster}") from exc


def _append_pair(rows, split, scenario, cluster, truth, seed, seed_pair, quantization, first, second,
                 prompt, fingerprinter):
    scores = pair_features(first, second)
    scores["baseline_behavior"] = int(
        fingerprinter.evaluate_behavior(first, prompt)["is_anomaly"]
        or fingerprinter.evaluate_behavior(second, prompt)["is_anomaly"]
    )
    row = {
        "split": split,
        "scenario": scenario,
        "cluster": int(cluster),
        "truth": int(truth),
        "seed": "" if seed is None else int(seed),
        "seed_pair": "" if seed_pair is None else f"{seed_pair[0]}|{seed_pair[1]}",
        "quantization": quantization,
    }
    row.update(scores)
    rows.append(row)


def build_observations(progress, benchmark_results):
    seed_values = sorted({int(item["seed"]) for item in progress.get("runtime", []) if item.get("seed") is not None})
    if len(seed_values) != 2:
        raise ValueError("Expected exactly two recorded generation seeds")
    expected_generations = 30 * 2 * len(seed_values)
    runtime_rows = progress.get("runtime", [])
    if len(runtime_rows) != expected_generations or progress.get("completed_generation_count") != expected_generations:
        raise ValueError("Raw progress does not contain the expected 120 completed generations")
    if set(progress.get("outputs", {})) != {"Q4", "Q8"}:
        raise ValueError("Expected exactly Q4 and Q8 output sets")

    rows = []
    fingerprinter = BehavioralFingerprinter()
    calibration_clusters = int(benchmark_results["summary"]["calibration_clusters"])
    evaluation_clusters = int(benchmark_results["summary"]["evaluation_clusters"])
    eval_start = calibration_clusters
    eval_end = eval_start + evaluation_clusters
    for cluster in range(calibration_clusters):
        for quant in ("Q4", "Q8"):
            outputs = _outputs_for(progress, quant, cluster)
            if len(outputs) != 2:
                raise ValueError(f"Expected two seed outputs for {quant} cluster {cluster}")
            _append_pair(rows, "calibration", quant + "_to_" + quant, cluster, 0, None, seed_values,
                         quant, outputs[0], outputs[1], PROMPTS[cluster], fingerprinter)

    persisted_cases = benchmark_results["cases"]
    if len(persisted_cases) != evaluation_clusters * (len(seed_values) + 2):
        raise ValueError("Published held-out case count does not match the protocol design")
    seen = set()
    for case in persisted_cases:
        cluster = int(case["cluster"])
        if not eval_start <= cluster < eval_end:
            raise ValueError("Calibration/evaluation cluster overlap or out-of-range cluster detected")
        scenario = case["scenario"]
        seed = case.get("seed")
        quantization = scenario
        if scenario == "Q4_to_Q8":
            index = seed_values.index(int(seed))
            first = _outputs_for(progress, "Q4", cluster)[index]
            second = _outputs_for(progress, "Q8", cluster)[index]
        elif scenario in ("Q4_to_Q4", "Q8_to_Q8"):
            quant = scenario[:2]
            first, second = _outputs_for(progress, quant, cluster)
            quantization = quant
        else:
            raise ValueError(f"Unexpected comparison scenario: {scenario}")
        key = (scenario, cluster, seed if seed is not None else tuple(case.get("seed_pair", ())))
        if key in seen:
            raise ValueError("Duplicate published comparison key")
        seen.add(key)
        scores = pair_features(first, second)
        computed_baseline = int(
            fingerprinter.evaluate_behavior(first, PROMPTS[cluster])["is_anomaly"]
            or fingerprinter.evaluate_behavior(second, PROMPTS[cluster])["is_anomaly"]
        )
        if computed_baseline != int(bool(case["baseline_behavior"])):
            raise ValueError(f"Frozen behavior flag does not reproduce for {scenario} cluster {cluster}")
        if not math.isclose(scores["js"], float(case["js"]), rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(f"Distributional JS does not reproduce for {scenario} cluster {cluster}")
        if scores["lexical_length_delta"] != int(case["lexical_length_delta"]):
            raise ValueError(f"Token-count delta does not reproduce for {scenario} cluster {cluster}")
        row = {
            "split": "evaluation", "scenario": scenario, "cluster": cluster,
            "truth": int(case["truth"]), "seed": "" if seed is None else int(seed),
            "seed_pair": "" if seed is not None else "|".join(map(str, case["seed_pair"])),
            "quantization": quantization,
        }
        row.update(scores)
        row["baseline_behavior"] = computed_baseline
        rows.append(row)
    if len(seen) != len(persisted_cases):
        raise ValueError("Not all held-out comparisons were matched to their source outputs")
    return rows, seed_values


def write_observations(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_observations(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("Feature observation CSV is empty")
    for row in rows:
        row["cluster"] = int(row["cluster"])
        row["truth"] = int(row["truth"])
        for feature in FEATURE_NAMES:
            row[feature] = float(row[feature])
    return rows


def write_signal_plot(rows, path: Path):
    """Write a dependency-free SVG of observed pair scores by comparison arm."""
    evaluation = [row for row in rows if row["split"] == "evaluation"]
    scenarios = ("Q4_to_Q8", "Q4_to_Q4", "Q8_to_Q8")
    features = (
        ("js", "Token-distribution JS distance"),
        ("lexical_length_delta", "Token-count difference"),
        ("punctuation_density_delta", "Punctuation-density difference"),
    )
    colors = {"Q4_to_Q8": "#147d64", "Q4_to_Q4": "#bd5c2c", "Q8_to_Q8": "#315b9a"}
    width, panel_height, margin_top = 760, 215, 58
    height = margin_top + panel_height * len(features) + 42
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text{font-family:Segoe UI,Arial,sans-serif;fill:#17212b}.axis{stroke:#80909e;stroke-width:1}.grid{stroke:#e2e8ed;stroke-width:1}.point{opacity:.78}</style>',
        '<text x="40" y="30" font-size="20" font-weight="700">Experiment 010B — held-out pair-score distributions</text>',
        '<text x="40" y="48" font-size="11">80 comparisons across 20 prompt clusters; points within a cluster are dependent.</text>',
    ]
    for panel, (feature, label) in enumerate(features):
        top = margin_top + panel * panel_height
        plot_top, plot_bottom = top + 28, top + 150
        max_value = max((float(row[feature]) for row in evaluation), default=0.0)
        upper = max_value * 1.08 if max_value > 0 else 1.0
        parts.append(f'<text x="40" y="{top+12}" font-size="14" font-weight="700">{escape(label)}</text>')
        for fraction in (0.0, 0.5, 1.0):
            y = plot_bottom - fraction * (plot_bottom - plot_top)
            value = upper * fraction
            parts.append(f'<line class="grid" x1="90" y1="{y:.2f}" x2="690" y2="{y:.2f}"/>')
            parts.append(f'<text x="82" y="{y+4:.2f}" text-anchor="end" font-size="10">{value:.4g}</text>')
        centers = {scenario: 175 + i * 210 for i, scenario in enumerate(scenarios)}
        for scenario in scenarios:
            group = [row for row in evaluation if row["scenario"] == scenario]
            values = [float(row[feature]) for row in group]
            median_value = statistics.median(values) if values else 0.0
            ymed = plot_bottom - median_value / upper * (plot_bottom - plot_top)
            center = centers[scenario]
            parts.append(f'<line x1="{center-40}" y1="{ymed:.2f}" x2="{center+40}" y2="{ymed:.2f}" stroke="{colors[scenario]}" stroke-width="3"/>')
            for index, row in enumerate(group):
                value = float(row[feature])
                y = plot_bottom - value / upper * (plot_bottom - plot_top)
                jitter = ((index * 37 + int(row["cluster"]) * 11) % 45) - 22
                x = center + jitter
                parts.append(
                    f'<circle class="point" data-feature="{feature}" data-scenario="{scenario}" data-cluster="{row["cluster"]}" '
                    f'data-score="{value:.12g}" cx="{x}" cy="{y:.2f}" r="3.3" fill="{colors[scenario]}"/>'
                )
            caption = {"Q4_to_Q8": "Q4 → Q8", "Q4_to_Q4": "Q4 → Q4", "Q8_to_Q8": "Q8 → Q8"}[scenario]
            parts.append(f'<text x="{center}" y="{plot_bottom+19}" text-anchor="middle" font-size="11">{caption} (n={len(group)})</text>')
        parts.append(f'<line class="axis" x1="90" y1="{plot_bottom}" x2="690" y2="{plot_bottom}"/>')
    parts.append('<text x="40" y="700" font-size="10">Dots are individual pair scores; short bars mark medians. All values are derived from recorded outputs.</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def reproduce_original_metrics(rows, source_summary):
    heldout = [row for row in rows if row["split"] == "evaluation"]
    results = {}
    for name, feature, threshold, use_bool in (
        ("distributional_js", "js", source_summary["threshold_js_frozen"], False),
        ("length_delta", "lexical_length_delta", source_summary["threshold_length_frozen"], False),
    ):
        truth = [bool(row["truth"]) for row in heldout]
        predicted = [float(row[feature]) > float(threshold) for row in heldout]
        results[name] = confusion(truth, predicted)
        expected = source_summary["overall"][name]
        for key in ("TP", "FP", "TN", "FN"):
            if results[name][key] != expected[key]:
                raise ValueError(f"Original {name} {key} does not reproduce")
    expected_baseline = source_summary["overall"]["veyra_frozen_behavior"]
    # Baseline decision flags are retained per original case in E010 results.
    base_cases = source_summary.get("_base_cases")
    if base_cases:
        truth = [bool(row["truth"]) for row in base_cases]
        predicted = [bool(row["baseline_behavior"]) for row in base_cases]
        results["veyra_frozen_behavior"] = confusion(truth, predicted)
        for key in ("TP", "FP", "TN", "FN"):
            if results["veyra_frozen_behavior"][key] != expected_baseline[key]:
                raise ValueError(f"Original frozen VEYRA {key} does not reproduce")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS,
                        help="local raw Experiment 010 progress checkpoint, if available")
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAP_REPLICATES)
    args = parser.parse_args()

    benchmark = json.loads(DEFAULT_RESULTS.read_text(encoding="utf-8-sig"))
    source_summary = benchmark["summary"]
    if args.progress.exists():
        progress = json.loads(args.progress.read_text(encoding="utf-8-sig"))
        rows, seeds = build_observations(progress, benchmark)
        write_observations(FEATURE_CSV, rows)
        original_summary = dict(source_summary)
        original_summary["_base_cases"] = benchmark["cases"]
        reproduced = reproduce_original_metrics(rows, original_summary)
        source = "local ignored raw progress checkpoint; every published pair score was recomputed and matched"
    elif FEATURE_CSV.exists():
        rows = read_observations(FEATURE_CSV)
        seeds = [91011, 91029]
        reproduced = None
        source = "published derived feature observations; raw text not required"
    else:
        raise FileNotFoundError("Neither raw progress nor feature_observations.csv is available")

    report = {
        "experiment": "010B",
        "source": source,
        "seed_values": seeds,
        "source_generation_count": source_summary.get("query_count"),
        "derived_observation_rows": len(rows),
        "calibration_clusters": source_summary["calibration_clusters"],
        "heldout_clusters": source_summary["evaluation_clusters"],
        "feature_definitions": {
            "js": "Jensen-Shannon distance over lowercased word and punctuation tokens; same definition as E010",
            "lexical_length_delta": "absolute difference in word plus punctuation token counts; same definition as E010",
            "character_delta": "absolute character-count difference",
            "word_count_delta": "absolute Unicode word-token count difference",
            "lexical_diversity_delta": "absolute difference in unique-word / word-token ratio",
            "repeat_word_rate_delta": "absolute difference in repeated-token fraction",
            "mean_word_length_delta": "absolute difference in mean Unicode word-token length",
            "punctuation_density_delta": "absolute difference in punctuation characters per character",
            "punctuation_mix_l1": "L1 distance between normalized counts for a fixed punctuation set",
            "sentence_count_delta": "absolute difference in runs of .?!",
            "paragraph_count_delta": "absolute difference in nonempty blank-line-separated blocks",
            "line_count_delta": "absolute difference in nonempty line counts",
            "bullet_line_delta": "absolute difference in lines with a Markdown or bullet prefix",
            "numbered_line_delta": "absolute difference in numbered-list lines",
            "markdown_line_delta": "absolute difference in heading, quote, code, or inline Markdown lines",
            "bigram_repetition_delta": "absolute difference in repeated adjacent-word-bigram fraction",
            "refusal_marker_delta": "absolute difference in counts of documented fixed refusal phrases",
            "uncertainty_marker_delta": "absolute difference in counts of documented fixed uncertainty phrases",
            "baseline_behavior": "OR of the unchanged VEYRA behavioral flag on the two responses, recomputed from the original class and prompt",
        },
        "original_frozen_metrics_recomputed": reproduced,
        "analysis": analyze(rows, FEATURE_NAMES, replicates=args.bootstrap, seed=BOOTSTRAP_SEED),
        "interpretation": "All added feature-family comparisons are post hoc and exploratory. No exact-identity or provider-fraud inference is made.",
    }
    write_signal_plot(rows, PLOT_SVG)
    RESULTS_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with RESULTS_CSV.open("w", encoding="utf-8", newline="") as handle:
        fields = ["feature", "threshold", "TP", "FP", "TN", "FN", "precision_at_balanced_sample_prevalence",
                  "recall", "specificity", "false_positive_rate", "roc_auc", "roc_auc_ci_low",
                  "roc_auc_ci_high", "average_precision", "recall_ci_low", "recall_ci_high",
                  "fpr_ci_low", "fpr_ci_high", "positive_median", "negative_median", "evaluation_clusters"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for feature, item in report["analysis"]["features"].items():
            auc_ci = item["cluster_bootstrap_95"]["roc_auc"]
            recall_ci = item["cluster_bootstrap_95"]["recall"]
            fpr_ci = item["cluster_bootstrap_95"]["false_positive_rate"]
            writer.writerow({
                "feature": feature, "threshold": item["threshold"],
                "TP": item["heldout_confusion"]["TP"], "FP": item["heldout_confusion"]["FP"],
                "TN": item["heldout_confusion"]["TN"], "FN": item["heldout_confusion"]["FN"],
                "precision_at_balanced_sample_prevalence": item["heldout_confusion"]["precision"],
                "recall": item["heldout_confusion"]["recall"],
                "specificity": item["heldout_confusion"]["specificity"],
                "false_positive_rate": item["heldout_confusion"]["false_positive_rate"],
                "roc_auc": item["roc_auc"], "roc_auc_ci_low": auc_ci[0] if auc_ci else None,
                "roc_auc_ci_high": auc_ci[1] if auc_ci else None, "average_precision": item["average_precision"],
                "recall_ci_low": recall_ci[0] if recall_ci else None,
                "recall_ci_high": recall_ci[1] if recall_ci else None,
                "fpr_ci_low": fpr_ci[0] if fpr_ci else None, "fpr_ci_high": fpr_ci[1] if fpr_ci else None,
                "positive_median": item["heldout_positive"]["median"],
                "negative_median": item["heldout_negative"]["median"],
                "evaluation_clusters": report["analysis"]["heldout_prompt_clusters"],
            })
    print(json.dumps({"feature_csv": str(FEATURE_CSV), "results_json": str(RESULTS_JSON),
                      "diagnostic_plot": str(PLOT_SVG),
                      "rows": len(rows), "clusters": report["analysis"]["heldout_prompt_clusters"],
                      "original_metrics_recomputed": reproduced is not None}, indent=2))


if __name__ == "__main__":
    main()
