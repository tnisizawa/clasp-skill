#!/usr/bin/env python3
"""Clone a GAS project into a dedicated empty working directory."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


class CloneError(RuntimeError):
    """Raised when the safe clone contract cannot be satisfied."""


def clone_project(script_id, target, clasp_executable, user=None, runner=subprocess.run, stream=None):
    """Clone a GAS project into a dedicated empty directory.

    stdout is a single-purpose channel here: by default (stream=None) the
    `clasp clone` child process inherits the caller's stdout, matching the
    CLI's own display behavior. Callers that print machine-readable output
    of their own (e.g. verify_remote_parity's JSON report) on the same
    stdout stream should pass stream=sys.stderr so clasp's chatter does not
    mix into that output.
    """
    target = Path(target).resolve()
    if target.exists():
        if not target.is_dir():
            raise CloneError(f"clone target is not a directory: {target}")
        if any(target.iterdir()):
            raise CloneError(f"clone target must be empty: {target}")
    else:
        target.mkdir(parents=True)

    command = [clasp_executable]
    if user:
        command.extend(["--user", user])
    command.extend(["clone", script_id])

    run_kwargs = {"cwd": target, "check": False}
    if stream is not None:
        run_kwargs["stdout"] = stream

    try:
        result = runner(command, **run_kwargs)
    except OSError as error:
        raise CloneError(f"failed to start clasp; clone target was left in place: {target}") from error
    if result.returncode != 0:
        raise CloneError(
            f"clasp clone failed with exit {result.returncode}; clone target was left in place: {target}"
        )

    if not (target / ".clasp.json").is_file():
        raise CloneError(f"clone config .clasp.json is missing from target root: {target}")
    if not any(target.rglob("appsscript.json")):
        raise CloneError(f"clone manifest appsscript.json is missing under target: {target}")

    return target


def build_parser():
    parser = argparse.ArgumentParser(
        description="Clone a GAS project into a dedicated empty directory and verify its outputs."
    )
    parser.add_argument("script_id", help="Apps Script project ID")
    parser.add_argument("target", help="new or empty target directory")
    parser.add_argument("--user", help="optional clasp named user")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    clasp_executable = shutil.which("clasp")
    if clasp_executable is None:
        print("clasp executable was not found on PATH", file=sys.stderr)
        return 1
    try:
        target = clone_project(args.script_id, args.target, clasp_executable, user=args.user)
    except CloneError as error:
        print(f"safe clasp clone failed: {error}", file=sys.stderr)
        return 1
    print(f"Clone completed in dedicated target: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
