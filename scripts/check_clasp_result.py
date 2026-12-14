#!/usr/bin/env python3
"""Fail closed when clasp reports an error with a successful exit code."""

from __future__ import annotations

import argparse
import re
import sys


FAILURE_PATTERNS = (
    re.compile(r"(?im)^\s*(?:error|exception)\s*:"),
    re.compile(r"(?i)permission denied|do not have permission"),
    re.compile(r"(?i)could not find credentials|no credentials"),
    re.compile(r"(?i)not (?:logged|signed) in|unauthori[sz]ed"),
    re.compile(r"(?i)invalid_grant"),
    re.compile(r"(?i)user has not enabled the apps script api"),
)
RUN_FAILURE_PATTERNS = (
    re.compile(
        r"(?is)\bscript function\b.*?\bnot found\b"
        r".*?\bdeployed as (?:an )?api executable\b"
    ),
    re.compile(r"(?im)^\s*unable to run script function\b"),
)
PUSH_SUCCESS_PATTERN = re.compile(
    r"(?m)^\s*(?:"
    r"Pushed (?:no files|one file|[\d,]+ files?)(?: at \d{1,2}:\d{2}:\d{2})?"
    r"|Script is already up to date"
    r")\.{1,2}\s*$"
)


def failure_guidance(operation: str, output: str) -> str:
    if operation == "push":
        return "clasp push verification failed: expected clasp's 'Pushed ...' success line was not found"
    if operation != "auth":
        return "clasp run verification failed"
    if re.search(r"(?i)could not find credentials|no credentials|not (?:logged|signed) in|invalid_grant", output):
        return (
            "named-user preflight failed: reauthenticate the same named user; "
            "do not retry with the default account"
        )
    if re.search(r"(?i)apps script api|script\.google\.com/home/usersettings", output):
        return (
            "named-user preflight failed: enable the Apps Script API for the same "
            "named user; do not retry with the default account"
        )
    return (
        "named-user preflight failed: verify access for the same named user; "
        "do not retry with the default account"
    )


def result_is_success(exit_code: int, output: str, operation: str = "") -> bool:
    if exit_code != 0:
        return False
    patterns = (
        FAILURE_PATTERNS + RUN_FAILURE_PATTERNS
        if operation == "run"
        else FAILURE_PATTERNS
    )
    if any(pattern.search(output) for pattern in patterns):
        return False
    if operation == "push" and not PUSH_SUCCESS_PATTERN.search(output):
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("auth", "run", "push"))
    parser.add_argument("exit_code", type=int)
    args = parser.parse_args()
    output = sys.stdin.read()

    if result_is_success(args.exit_code, output, args.operation):
        return 0

    print(failure_guidance(args.operation, output), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
