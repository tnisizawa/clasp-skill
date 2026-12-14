#!/usr/bin/env python3
"""Compare local GAS sources with a clasp pull made in a temporary directory."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


SOURCE_SUFFIXES = {".gs", ".js"}
OTHER_PUSH_FILES = {".html"}
DEFAULT_IGNORE_PATTERNS = (
    "**/**",
    "!**/appsscript.json",
    "!**/*.gs",
    "!**/*.js",
    "!**/*.ts",
    "!**/*.html",
    ".git/**",
    "node_modules/**",
)


class ComparisonError(ValueError):
    """The directory pair cannot be compared safely."""


@dataclass(frozen=True)
class SourceFile:
    path: Path
    relative: Path


def _logical_key(relative: Path) -> str | None:
    if relative.name == "appsscript.json":
        return relative.as_posix()
    suffix = relative.suffix.lower()
    if suffix in SOURCE_SUFFIXES:
        return relative.with_suffix("").as_posix()
    if suffix in OTHER_PUSH_FILES:
        return relative.as_posix()
    return None


def _compile_ignore_pattern(pattern: str, config_path: Path) -> tuple[bool, re.Pattern[str]]:
    if pattern.startswith("!!"):
        raise ComparisonError(f"unsupported ignore pattern in {config_path}: {pattern}")
    negated = pattern.startswith("!")
    if negated:
        pattern = pattern[1:]
    if not pattern:
        raise ComparisonError(f"empty ignore pattern in {config_path}")
    if "\\" in pattern or any(character in pattern for character in "[]{}()"):
        raise ComparisonError(f"unsupported ignore pattern in {config_path}: {pattern}")

    if pattern.startswith("./"):
        pattern = pattern[2:]
    if any("**" in segment and segment != "**" for segment in pattern.split("/")):
        raise ComparisonError(f"unsupported ignore pattern in {config_path}: {pattern}")

    regex_parts = ["^"]
    index = 0
    while index < len(pattern):
        character = pattern[index]
        if character == "*":
            if index + 1 < len(pattern) and pattern[index + 1] == "*":
                index += 2
                if index < len(pattern) and pattern[index] == "/":
                    regex_parts.append("(?:.*/)?")
                    index += 1
                else:
                    regex_parts.append(".*")
                continue
            regex_parts.append("[^/]*")
        elif character == "?":
            regex_parts.append("[^/]")
        else:
            regex_parts.append(re.escape(character))
        index += 1
    regex_parts.append("$")
    return negated, re.compile("".join(regex_parts))


def load_ignore_patterns(project_root: Path) -> list[tuple[bool, re.Pattern[str]]]:
    config_path = project_root / ".claspignore"
    if not config_path.exists():
        return [
            _compile_ignore_pattern(pattern, config_path)
            for pattern in DEFAULT_IGNORE_PATTERNS
        ]

    patterns = []
    for raw_line in config_path.read_text(encoding="utf-8-sig").splitlines():
        pattern = raw_line
        if not pattern:
            continue
        patterns.append(_compile_ignore_pattern(pattern, config_path))
    return patterns


def _is_ignored(
    relative: Path,
    patterns: list[tuple[bool, re.Pattern[str]]],
) -> bool:
    ignored = bool(patterns and patterns[0][0])
    relative_posix = relative.as_posix()
    for negated, pattern in patterns:
        if pattern.fullmatch(relative_posix):
            ignored = not negated
    return ignored


def load_clasp_config(
    project_root: Path,
    config_path: Path | None = None,
) -> tuple[Path | None, dict]:
    project_root = project_root.resolve()
    explicit = config_path is not None
    config_path = Path(config_path) if explicit else project_root / ".clasp.json"
    if not config_path.is_absolute():
        config_path = project_root / config_path
    config_path = config_path.resolve()
    if not config_path.is_relative_to(project_root):
        raise ComparisonError("clasp config must be inside project root")
    if not config_path.exists():
        if explicit:
            raise ComparisonError(f"clasp config does not exist: {config_path}")
        return None, {}

    try:
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ComparisonError(f"failed to read {config_path}: {exc}") from exc

    if not isinstance(config, dict):
        raise ComparisonError(f"expected a configuration object in {config_path}")
    return config_path, config


def resolve_source_root(project_root: Path, config_path: Path | None = None) -> Path:
    project_root = project_root.resolve()
    resolved_config, config = load_clasp_config(project_root, config_path)
    if resolved_config is None:
        return project_root

    source_key = "srcDir" if config.get("srcDir") else "rootDir"
    source_dir = config.get(source_key) or "."
    if not isinstance(source_dir, str):
        raise ComparisonError(f"invalid {source_key} in {resolved_config}")

    source_dir_path = Path(source_dir)
    if source_dir_path.is_absolute():
        raise ComparisonError(f"{source_key} must be relative in {resolved_config}")

    source_root = (project_root / source_dir_path).resolve()
    if not source_root.is_relative_to(project_root):
        raise ComparisonError(f"{source_key} escapes project root in {resolved_config}")
    if not source_root.is_dir():
        raise ComparisonError(f"{source_key} does not exist in {resolved_config}: {source_dir}")
    return source_root


def collect_sources(
    project_root: Path,
    *,
    apply_ignore: bool = False,
    config_path: Path | None = None,
) -> dict[str, SourceFile]:
    project_root = project_root.resolve()
    source_root = resolve_source_root(project_root, config_path)
    ignore_patterns = load_ignore_patterns(project_root) if apply_ignore else []
    sources: dict[str, SourceFile] = {}
    for path in sorted(source_root.rglob("*"), key=lambda item: item.as_posix()):
        if not path.is_file():
            continue
        source_relative = path.relative_to(source_root)
        display_relative = path.relative_to(project_root)
        if _is_ignored(source_relative, ignore_patterns):
            continue
        if source_relative.suffix.lower() == ".ts":
            raise ComparisonError(
                "TypeScript source cannot be compared safely because build freshness "
                f"is unverified: {display_relative.as_posix()}"
            )
        key = _logical_key(source_relative)
        if key is None:
            continue
        if key in sources:
            first = sources[key].relative.as_posix()
            raise ComparisonError(
                f"ambiguous GAS source pair for {key}: {first}, {display_relative.as_posix()}"
            )
        sources[key] = SourceFile(path=path, relative=display_relative)
    return sources


def normalized_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8-sig")
    return text.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n")


def compare_directories(
    local_root: Path,
    remote_root: Path,
    *,
    local_config: Path | None = None,
) -> dict[str, list[str]]:
    local = collect_sources(local_root, apply_ignore=True, config_path=local_config)
    remote = collect_sources(remote_root)
    report = {"same": [], "different": [], "local_only": [], "remote_only": []}

    for key in sorted(local.keys() | remote.keys()):
        local_file = local.get(key)
        remote_file = remote.get(key)
        if local_file and remote_file:
            category = (
                "same"
                if normalized_text(local_file.path) == normalized_text(remote_file.path)
                else "different"
            )
            report[category].append(local_file.relative.as_posix())
        elif local_file:
            report["local_only"].append(local_file.relative.as_posix())
        elif remote_file:
            report["remote_only"].append(remote_file.relative.as_posix())

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Classify drift between local GAS files and a temporary clasp pull."
    )
    parser.add_argument("local_root", type=Path)
    parser.add_argument("remote_root", type=Path)
    parser.add_argument("--local-config", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    local_root = args.local_root.resolve()
    remote_root = args.remote_root.resolve()
    if not local_root.is_dir():
        parser.error(f"local root is not a directory: {local_root}")
    if not remote_root.is_dir():
        parser.error(f"remote root is not a directory: {remote_root}")

    try:
        report = compare_directories(
            local_root,
            remote_root,
            local_config=args.local_config,
        )
    except (ComparisonError, OSError, UnicodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    else:
        for category, paths in report.items():
            for path in paths:
                print(f"{category}\t{path}")
    return 2 if report["different"] or report["local_only"] or report["remote_only"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
