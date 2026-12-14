#!/usr/bin/env python3
"""Run ``clasp push --force`` without Node's deprecated shell+args path."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

# check_clasp_result.py lives alongside this script.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_clasp_result import failure_guidance, result_is_success  # noqa: E402


class PushLauncherError(RuntimeError):
    """The platform launcher needed for clasp could not be resolved."""


def resolve_named_user(cwd: Path) -> str | None:
    """Resolve the clasp named user from ``.clasp-user`` next to ``.clasp.json``.

    The base directory is found the same way clasp's own ``findProjectRootDir``
    resolves ``.clasp.json``: walk ``cwd`` and its parents and stop at the first
    directory containing ``.clasp.json`` (falling back to ``cwd`` if none is
    found), so a push run from a subdirectory still picks up the project's
    ``.clasp-user``. If ``.clasp-user`` exists and its first line is non-empty,
    that value is the named user. If the file exists but cannot be read, or
    exists but its first line is empty (no named user configured), fail closed
    (raise) instead of silently falling back to the default account, matching
    ``references/deploy.md``'s fail-closed semantics for named-user resolution.
    """
    base = cwd
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".clasp.json").exists():
            base = candidate
            break
    return read_named_user(base)


def read_named_user(base: Path) -> str | None:
    """Read only this project's marker; never inherit another project's user."""
    marker = base / ".clasp-user"
    if not marker.exists():
        return None
    try:
        lines = marker.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        raise PushLauncherError(f".clasp-user exists but could not be read: {exc}") from exc
    first_line = lines[0] if lines else ""
    user = first_line.strip()
    if not user:
        raise PushLauncherError(
            ".clasp-user exists but is empty; refusing to fall back to default account"
        )
    return user


def build_command(
    *,
    user: str | None,
    project: Path | None = None,
    platform: str = sys.platform,
    which: Callable[[str], str | None] = shutil.which,
) -> list[str]:
    if user is not None and not user.strip():
        raise PushLauncherError("--user must be non-empty; refusing to fall back to default account")
    clasp_args = [*(["--user", user] if user else []),
                  *(["--project", str(project)] if project is not None else []),
                  "push", "--force"]
    if platform == "win32":
        pwsh = which("pwsh.exe") or which("pwsh")
        if not pwsh:
            raise PushLauncherError("pwsh executable was not found on PATH")
        # pwsh の `-Command <string>` は後続の位置引数を $args へ渡すのではなく、
        # コマンドテキストへ連結して再パースする（pwsh 7.4+ の `-CommandWithArgs`
        # と異なる）。そのため各引数を PowerShell の単一引用符リテラルとして
        # 自前でエスケープし、1本の -Command 文字列へ埋め込む（後続 argv は渡さない）。
        quoted = " ".join("'" + arg.replace("'", "''") + "'" for arg in clasp_args)
        return [
            pwsh,
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
            f"& clasp {quoted}; "
            "if ($null -ne $LASTEXITCODE) { exit $LASTEXITCODE }; exit 1",
        ]
    clasp = which("clasp")
    if not clasp:
        raise PushLauncherError("clasp executable was not found on PATH")
    return [clasp, *clasp_args]


def run_push(
    *,
    user: str | None,
    project: Path | None = None,
    platform: str = sys.platform,
    which: Callable[[str], str | None] = shutil.which,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    command = build_command(user=user, project=project, platform=platform, which=which)
    result = runner(command, check=False, shell=False, capture_output=True,
                    text=True, encoding="utf-8", errors="replace")
    output = (result.stdout or "") + (result.stderr or "")
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    exit_code = int(result.returncode)
    if not result_is_success(exit_code, output, operation="push"):
        if exit_code == 0:
            print(failure_guidance("push", output), file=sys.stderr)
        return exit_code if exit_code != 0 else 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", help="optional clasp named user")
    parser.add_argument("--project", type=Path,
                        help="existing clasp config file; passed directly without swapping .clasp.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project = args.project.resolve() if args.project is not None else None
        if project is not None and not project.is_file():
            raise PushLauncherError("--project must name an existing config file")
        user = args.user
        if user is not None and not user.strip():
            raise PushLauncherError("--user must be non-empty; refusing to fall back to default account")
        if user is None:
            user = read_named_user(project.parent) if project is not None else resolve_named_user(Path.cwd())
        return run_push(user=user, project=project)
    except (PushLauncherError, OSError, UnicodeError) as exc:
        print(f"clasp push launcher failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
