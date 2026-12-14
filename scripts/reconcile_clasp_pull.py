#!/usr/bin/env python3
"""Classify .js/.gs pairs produced by clasp pull without deleting files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# check_remote_drift.py lives alongside this script. Import its normalized_text
# so both scripts share one CRLF / lone-CR / trailing-newline normalization
# (C18: two independently-drifted implementations previously mis-classified
# .js/.gs pairs that differed only by trailing newline).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_remote_drift import ComparisonError, normalized_text, resolve_source_root  # noqa: E402


EXCLUDED_DIRS = {".git", "node_modules"}


def source_files(scan_root: Path, suffix: str) -> dict[Path, Path]:
    files: dict[Path, Path] = {}
    for path in scan_root.rglob(f"*{suffix}"):
        relative = path.relative_to(scan_root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        files[relative.with_suffix("")] = path
    return files


def reconcile(root: Path) -> dict[str, list[str]]:
    # C5: scan rootDir/srcDir (resolve_source_root), not the project root,
    # so this stays in sync with check_remote_drift.py's walk when a project
    # uses a non-default rootDir. Relative paths in the report stay root-based.
    scan_root = resolve_source_root(root)
    js_files = source_files(scan_root, ".js")
    gs_files = source_files(scan_root, ".gs")
    report = {"identical": [], "different": [], "js_only": [], "gs_only": []}

    for stem in sorted(js_files.keys() | gs_files.keys(), key=lambda item: item.as_posix()):
        js_path = js_files.get(stem)
        gs_path = gs_files.get(stem)
        if js_path and gs_path:
            category = "identical" if normalized_text(js_path) == normalized_text(gs_path) else "different"
            report[category].append(js_path.relative_to(root).as_posix())
        elif js_path:
            report["js_only"].append(js_path.relative_to(root).as_posix())
        elif gs_path:
            report["gs_only"].append(gs_path.relative_to(root).as_posix())

    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error(f"project root is not a directory: {root}")

    try:
        report = reconcile(root)
    except (ComparisonError, OSError, UnicodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    else:
        for category, paths in report.items():
            for path in paths:
                print(f"{category}\t{path}")
    return 2 if report["different"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
