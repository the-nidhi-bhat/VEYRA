"""Build a path-relative SHA-256 manifest for the reviewed local release set."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "experiment_014" / "release_candidate_manifest.json"
EXTRA_RELEASE_FILES = (
    "experiment_014/final_release_report.md",
    "experiment_014/build_release_manifest.py",
)
EXCLUDED_TRACKED_PREFIXES = (
    "experiment_013/failures/",
)
EXCLUDED_TRACKED_FILES = {
    "experiment_013/failures/last_failed_run.json",
}
SENSITIVE_PARTS = {
    ".venv", "venv", "__pycache__", "node_modules", "models", "runtime", "cache",
}
SENSITIVE_SUFFIXES = {
    ".key", ".pem", ".p12", ".pfx", ".gguf", ".safetensors", ".zip", ".pyc",
}
SENSITIVE_NAMES = {
    ".env", "evidence_ledger.jsonl", "evidence_ledger.anchor.json", "monitoring_baseline.json",
}


def tracked_paths():
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
    )
    return sorted(path for path in result.stdout.decode("utf-8").split("\0") if path)


def is_sensitive(path: str) -> bool:
    item = Path(path)
    lowered = path.lower().replace("\\", "/")
    parts = {part.lower() for part in item.parts}
    return (
        any(part in SENSITIVE_PARTS for part in parts)
        or item.name.lower() in SENSITIVE_NAMES
        or item.suffix.lower() in SENSITIVE_SUFFIXES
        or lowered.endswith(".env")
    )


def entry(path: str):
    absolute = ROOT / Path(path)
    if not absolute.is_file() or absolute.is_symlink():
        raise ValueError(f"release candidate entry is missing or unsafe: {path}")
    digest = hashlib.sha256()
    with absolute.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": path.replace("\\", "/"), "size_bytes": absolute.stat().st_size,
            "sha256": digest.hexdigest()}


def main():
    tracked = tracked_paths()
    selected = []
    excluded = []
    output_relative = str(OUTPUT.relative_to(ROOT)).replace("\\", "/")
    for path in tracked:
        if path.replace("\\", "/") == output_relative:
            excluded.append({"path": path, "reason": "manifest cannot include its own hash"})
            continue
        if path in EXCLUDED_TRACKED_FILES or any(path.startswith(prefix) for prefix in EXCLUDED_TRACKED_PREFIXES):
            excluded.append({"path": path, "reason": "unreviewed historical failure export; retained in working repository"})
            continue
        if is_sensitive(path):
            excluded.append({"path": path, "reason": "sensitive or generated artifact pattern"})
            continue
        selected.append(path)

    for path in EXTRA_RELEASE_FILES:
        if path not in selected:
            selected.append(path)

    entries = [entry(path) for path in sorted(set(selected))]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    author = subprocess.run(["git", "config", "user.name"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    email = subprocess.run(["git", "config", "user.email"], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.strip()
    changed = set(subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=ROOT, check=True,
                                 capture_output=True, text=True).stdout.splitlines())
    changed.discard(output_relative)
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "-z"],
                               cwd=ROOT, check=True, capture_output=True).stdout.decode("utf-8").split("\0")
    changed.update(
        path for path in untracked if path and path != output_relative
        and not path.replace("\\", "/").startswith("experiment_011/failures/")
    )

    manifest = {
        "format": "veyra-release-candidate-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "branch": branch,
        "source_commit": head,
        "configured_git_author": f"{author} <{email}>",
        "working_tree_changes_at_generation": sorted(changed),
        "package_type": "reviewed source and research manifest; no binary archive created",
        "entry_count": len(entries),
        "entries": entries,
        "tracked_exclusions": excluded,
        "untracked_exclusions": [
            {
                "path": f"experiment_011/failures/attempt_{index:03d}/benchmark_results.{suffix}",
                "reason": "pre-existing historical untracked failure output; preserved and excluded",
            }
            for index in range(1, 5) for suffix in ("csv", "json")
        ],
        "general_exclusions": [
            "environment files other than the reviewed .env.example template",
            "private keys, evidence ledgers, anchors, tokens, and credentials",
            "model weights, inference runtimes, caches, virtual environments, archives, and logs",
            "unreviewed historical Experiment 013 failure exports listed above",
        ],
        "limitations": [
            "The manifest output is excluded from its own entries to avoid recursive self-hashing.",
            "The manifest hashes files for integrity; it does not itself package files or attest scientific claims.",
            "Rebuild after the final report commit to bind the manifest to the final source commit.",
        ],
    }
    OUTPUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(OUTPUT.relative_to(ROOT)), "entries": len(entries),
                      "tracked_exclusions": len(excluded), "source_commit": head}, indent=2))


if __name__ == "__main__":
    main()
