# Web エディタの変更を取り込む（clasp pull の日常運用）

**棲み分け**: 初回接続（ローカルとクラウドを初めてつなぐ）は `references/init.md` を使う。
このファイルは**接続済みプロジェクト**で、Web エディタ側の編集をローカルへ取り込む日常同期の手順。
「clasp pull は全ファイル上書き」の詳細な背景は init.md ケースA を出典とする。

## 大前提: clasp pull は全ファイル上書き

`clasp pull` はクラウド側の内容で**ローカルの対象ファイルをすべて上書き**する。
マージはしない。ローカルにしかない変更は消える。だから git が頼みの綱になる。

## 作業ツリーを汚さずリモートとの差分を確認する

この節は**既存ウェブアプリの更新時だけ**使う。通常のライブラリ更新や単発スクリプトには課さない。

先に `SKILL.md` の認証 preflight を実行し、`.clasp-user` の named user が認証済みであることを確認する。Bash/PowerShell ツールは呼び出し間でシェル状態を保持しないため、preflight を実行済みでも別 tool call では変数は引き継がれない。下のコードブロックはいずれも冒頭で `.clasp-user` から `CLASP_USER_ARGS` / `$ClaspUserArgs` を再解決する。`.clasp-user` があるのに解決できない場合は fail-closed で停止し、default アカウントへは進まない。

PowerShellでは `git archive` をPATH上のMSYS tarへpipeしない。Windowsのdrive pathがremote指定と誤認されるため、この節の一時pullを使う。

Git Bash:

```bash
LOCAL_ROOT="$(pwd)"
CLASP_USER_ARGS=()
if [ -f "$LOCAL_ROOT/.clasp-user" ]; then
  CLASP_USER="$(head -n 1 "$LOCAL_ROOT/.clasp-user" | tr -d '\r\n' | xargs)"
  if [ -n "$CLASP_USER" ]; then
    CLASP_USER_ARGS=(--user "$CLASP_USER")
  else
    echo "Error: .clasp-user exists but is empty; refusing to fall back to default account" >&2
    exit 1
  fi
fi
REMOTE_TMP="$(mktemp -d)"
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
CLEANUP_SCRIPT="$CLASP_SKILL_DIR/scripts/remove_temp_dir.py"
[ -f "$CLEANUP_SCRIPT" ] || { echo "Error: remove_temp_dir.py not found" >&2; exit 127; }
cleanup_remote_tmp() {
  original_status=$?
  cleanup_status=0
  trap - EXIT
  if [ -n "${REMOTE_TMP:-}" ] && [ -d "$REMOTE_TMP" ]; then
    python "$CLEANUP_SCRIPT" -- "$REMOTE_TMP" >/dev/null || cleanup_status=$?
    if [ -d "$REMOTE_TMP" ]; then
      echo "Error: temp path remains after cleanup: $REMOTE_TMP" >&2
      cleanup_status=1
    fi
  fi
  if [ "$original_status" -ne 0 ]; then
    exit "$original_status"
  fi
  exit "$cleanup_status"
}
trap cleanup_remote_tmp EXIT
cp "$LOCAL_ROOT/.clasp.json" "$REMOTE_TMP/.clasp.json"
PULL_STATUS=0
(
  cd "$REMOTE_TMP"
  clasp "${CLASP_USER_ARGS[@]}" pull
) || PULL_STATUS=$?
[ "$PULL_STATUS" -eq 0 ] || exit "$PULL_STATUS"
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
DRIFT_CHECK="$CLASP_SKILL_DIR/scripts/check_remote_drift.py"
DRIFT_STATUS=0
python "$DRIFT_CHECK" "$LOCAL_ROOT" "$REMOTE_TMP" --json || DRIFT_STATUS=$?
[ "$DRIFT_STATUS" -eq 0 ] || exit "$DRIFT_STATUS"
```

PowerShell:

```powershell
$LocalRoot = (Get-Location).Path
$ClaspUserArgs = @()
$ClaspUserFile = Join-Path $LocalRoot '.clasp-user'
if (Test-Path -LiteralPath $ClaspUserFile) {
  $ClaspUser = (Get-Content -LiteralPath $ClaspUserFile -TotalCount 1).Trim()
  if ($ClaspUser) {
    $ClaspUserArgs = @('--user', $ClaspUser)
  } else {
    throw '.clasp-user exists but is empty; refusing to fall back to default account'
  }
}
$ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
$TempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$RemoteTmp = Join-Path $TempRoot ("clasp-drift-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $RemoteTmp -ErrorAction Stop | Out-Null
try {
  Copy-Item -LiteralPath (Join-Path $LocalRoot '.clasp.json') -Destination $RemoteTmp -ErrorAction Stop
  Push-Location -LiteralPath $RemoteTmp -ErrorAction Stop
  try {
    & clasp @ClaspUserArgs pull
    if ($LASTEXITCODE -ne 0) { throw 'clasp pull failed' }
  } finally {
    Pop-Location
  }
  $ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
  if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
  $DriftCheck = Join-Path $ClaspSkillDir 'scripts/check_remote_drift.py'
  python $DriftCheck $LocalRoot $RemoteTmp --json
  if ($LASTEXITCODE -ne 0) { throw 'remote drift detected or comparison unsupported' }
} finally {
  if (Test-Path -LiteralPath $RemoteTmp) {
    $ResolvedRemoteTmp = [IO.Path]::GetFullPath($RemoteTmp)
    if (-not $ResolvedRemoteTmp.StartsWith($TempRoot, [StringComparison]::OrdinalIgnoreCase)) {
      throw "refusing to remove non-temp path: $ResolvedRemoteTmp"
    }
    $CleanupScript = Join-Path $ClaspSkillDir 'scripts/remove_temp_dir.py'
    if (-not (Test-Path -LiteralPath $CleanupScript -PathType Leaf)) {
      throw "remove_temp_dir.py not found: $CleanupScript"
    }
    python $CleanupScript -- $ResolvedRemoteTmp
    $CleanupStatus = $LASTEXITCODE
    if ($CleanupStatus -ne 0 -or (Test-Path -LiteralPath $ResolvedRemoteTmp)) {
      throw "failed to remove temp path: $ResolvedRemoteTmp"
    }
  }
}
```

両shellとも同梱の `scripts/remove_temp_dir.py` をPythonで直接起動する（OSの一時ディレクトリ配下だけを削除し、それ以外のパス・symlinkは拒否する）。
`python <remove_temp_dir.py> -- <path>` の `--` はoption終端。素の再帰削除コマンドは使わない。
EXIT trapは本体の失敗statusを保持し、本体成功後の後始末失敗・path残存も非zeroにする。

`check_remote_drift.py` は clasp v3 が一時ディレクトリへ降ろした `.js` とローカルの `.gs`、HTML、`appsscript.json` を分類する。`different`、`local_only`、`remote_only` のどれかがある場合と、安全に比較できない場合は exit 2 で停止する。片側だけのファイルは変更方向を証明できないため安全扱いにしない。入力ファイルは変更しない。

一時ディレクトリは比較完了後に削除する。exit 2（`remote_only` や意図しない `different` がある場合）は `clasp push` へ進まない。一方、push 対象として意図した local_only / different（今回コミットしたローカル変更）だけなら blocking とせず push を継続してよい。

## 手順

先に SKILL.md の named-user preflight（「0. プロジェクトローカルの clasp user 確認」節）を実行する。preflight を実行済みでも、別 tool call では変数が引き継がれないため、下のコードブロック冒頭で `.clasp-user` から `CLASP_USER_ARGS` を再解決してから `clasp pull` に付ける（default fallback しない）。これは上の「作業ツリーを汚さずリモートとの差分を確認する」節と同じ preflight であり、再解決ロジックも同じ形にしている。

```bash
# 1. git が clean であることを確認（未コミット変更があるなら先にコミット or stash）
git status --porcelain
# → 出力が空であること。空でなければ:
#    git stash --include-untracked  （推奨: 未追跡ファイルも含めて一時退避）
#    または git add -A && git commit -m "WIP: pull 前の退避"
#      ※ git add -A は .clasprc.json などの秘密情報を誤ってコミットするリスクがある。
#         差分を git status / git diff で確認したうえで選択的に add すること。

# 2. クラウド側の変更を取り込む（named user があれば必ず付ける。.clasp-user から再解決する）
CLASP_USER_ARGS=()
if [ -f .clasp-user ]; then
  CLASP_USER="$(head -n 1 .clasp-user | tr -d '\r\n' | xargs)"
  if [ -n "$CLASP_USER" ]; then
    CLASP_USER_ARGS=(--user "$CLASP_USER")
  else
    echo "Error: .clasp-user exists but is empty; refusing to fall back to default account" >&2
    exit 1
  fi
fi
clasp "${CLASP_USER_ARGS[@]}" pull

# 3. 何が変わったかを git で確認
git diff
git status
# ※ 特に appsscript.json の timeZone を確認する。clasp pull/create は滞在地の TZ
#    （America/New_York 等）に汚染することがあるため、変わっていたらプロジェクトの正 TZ に戻す。
#    確認: grep timeZone appsscript.json

# 4. 意図しない上書きがあれば、ファイル単位で元に戻す
git checkout -- <file>
```

## `.gs` を追跡するrepoで `.js` が生成された場合

通常の `.js` repoでは追加作業は不要。既存の `.gs` と同名の `.js` が生成された場合だけ、削除前に決定論的helperで内容を照合する。helperは分類だけを行い、ファイルを削除しない。

```bash
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
python "$CLASP_SKILL_DIR/scripts/reconcile_clasp_pull.py" "$(pwd)" --json
```

PowerShellではproject rootを明示する。

```powershell
$ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
$Reconcile = Join-Path $ClaspSkillDir 'scripts/reconcile_clasp_pull.py'
python $Reconcile (Get-Location).Path --json
```

- `different` が1件でもあればexit 2になる。そこで停止し、`.gs`と`.js`のどちらを採用するか利用者へ確認する。
- `js_only` / `gs_only` は片側しかないため削除候補にしない。
- `different` が空のときだけ、`identical` に列挙されたPOSIX形式の `.js` を1件ずつ削除する（ごみ箱経由で消せる削除ツールがあればそれを使い、無ければ `git rm`。git管理下なので `git checkout -- <path>` で戻せる。削除後のpath不在も確認する）。
- 最後に `git status --porcelain` を実行し、意図した `.gs` の更新以外が残っていないことを確認する。

## ローカル・クラウド両方に変更がある場合

順序が重要。**先に pull、diff で統合、最後に push**。

1. ローカルの変更をコミットしておく（退避点を作る）
2. `clasp pull` → ローカルがクラウド版で上書きされる
3. `git diff HEAD` でクラウド側の変更点を確認
4. 必要なローカル変更を `git checkout -p` や手編集で復元・統合する
5. 統合結果を `clasp push` でクラウドへ反映（push 手順は SKILL.md「push フロー」節）

## やってはいけないこと

- git が dirty なまま `clasp pull` → ローカルの未保存変更が消えても復元できない
- pull と push の順序を逆にする → クラウド側の編集（Web エディタでの修正）を push で潰す
