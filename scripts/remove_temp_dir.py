#!/usr/bin/env python3
"""clasp pull の一時ディレクトリを後始末する（OS の一時ディレクトリ配下だけ削除する）。

使い方: remove_temp_dir.py [-v] -- <削除するディレクトリ>

- 引数のディレクトリが OS の一時ディレクトリ（tempfile.gettempdir()）の配下にあるときだけ削除する。
  一時ディレクトリそのもの・その外側・シンボリックリンクは拒否する（誤指定で作業ツリーを消さないため）。
- 回収できるごみ箱が欲しい場合は、環境変数 CLASP_TRASH_SCRIPT に同じ引数形式
  （`<script> [-v] -- <path>`）のスクリプトを指定する。pull.md はそれを優先して呼ぶ。
- 終了コード: 0=削除した/もう無い、1=削除に失敗、2=拒否（対象が一時ディレクトリ配下でない等）。
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path


def resolve_temp_target(raw: str, temp_root: Path | None = None) -> Path:
    """削除対象を検証して解決済みの Path を返す。拒否すべきときは ValueError。"""
    root = (temp_root or Path(tempfile.gettempdir())).resolve()
    target = Path(raw)
    if target.is_symlink():
        raise ValueError(f"symlink は削除しません: {raw}")
    resolved = target.resolve()
    if resolved == root:
        raise ValueError(f"一時ディレクトリそのものは削除しません: {resolved}")
    if root not in resolved.parents:
        raise ValueError(f"一時ディレクトリ配下ではないため削除しません: {resolved}")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="一時ディレクトリを後始末する")
    parser.add_argument("-v", "--verbose", action="store_true", help="削除したパスを表示する")
    parser.add_argument("path", help="削除する一時ディレクトリ（`--` の後ろに置く）")
    args = parser.parse_args(argv)

    try:
        target = resolve_temp_target(args.path)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if not target.exists():
        return 0
    try:
        shutil.rmtree(target)
    except OSError as exc:
        print(f"Error: 削除に失敗しました: {target} ({exc})", file=sys.stderr)
        return 1
    if target.exists():
        print(f"Error: 削除後もパスが残っています: {target}", file=sys.stderr)
        return 1
    if args.verbose:
        print(f"removed: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
