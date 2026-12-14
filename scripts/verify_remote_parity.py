#!/usr/bin/env python3
"""Clone a GAS project in system temp and compare it with local push sources."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from check_remote_drift import ComparisonError, compare_directories, load_clasp_config
from safe_clasp_clone import CloneError, clone_project


class ParityError(ValueError):
    """The read-only remote parity contract cannot be satisfied."""


def verify_remote_parity(
    project_root,
    config_path,
    clasp_executable,
    *,
    user=None,
    clone=clone_project,
    temp_factory=tempfile.TemporaryDirectory,
):
    """Read-only remote parity check.

    Contract: stdout carries the JSON report line only (see main()). The
    clasp clone child process invoked here is therefore routed to stderr
    so its chatter never mixes into that stdout stream.
    """
    project_root = Path(project_root).resolve()
    if not project_root.is_dir():
        raise ParityError(f"project root is not a directory: {project_root}")

    config_path = Path(config_path)
    if not config_path.is_absolute():
        config_path = project_root / config_path
    try:
        _resolved_config, config = load_clasp_config(project_root, config_path)
    except ComparisonError as exc:
        raise ParityError(str(exc)) from exc

    script_id = config.get("scriptId")
    if not isinstance(script_id, str) or not script_id.strip():
        raise ParityError("clasp config must contain a non-empty scriptId")

    with temp_factory(prefix="clasp-remote-parity-") as temp_value:
        temp_root = Path(temp_value).resolve()
        if temp_root == project_root or temp_root.is_relative_to(project_root):
            raise ParityError("system temp directory must be outside project root")
        remote_root = temp_root / "remote"
        clone(script_id.strip(), remote_root, clasp_executable, user=user, stream=sys.stderr)
        return compare_directories(
            project_root,
            remote_root,
            local_config=config_path,
        )


def build_parser():
    parser = argparse.ArgumentParser(
        description="Read-only remote parity check using a dedicated system temp clone."
    )
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--config", type=Path, default=Path(".clasp.json"))
    parser.add_argument("--user", help="optional clasp named user")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    clasp_executable = shutil.which("clasp")
    if clasp_executable is None:
        print("remote parity failed: clasp executable was not found on PATH", file=sys.stderr)
        return 1
    try:
        report = verify_remote_parity(
            args.project_root,
            args.config,
            clasp_executable,
            user=args.user,
        )
    except (ParityError, CloneError, ComparisonError, OSError, UnicodeError) as exc:
        print(f"remote parity failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 2 if report["different"] or report["local_only"] or report["remote_only"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
