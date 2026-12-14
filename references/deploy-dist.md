# deploy-dist.sh（マルチ環境 push）

開発用/リリース用など複数の GAS プロジェクトがある場合に、`.clasp.dist.json` を一時的に `.clasp.json` にスワップして、配布版 project へ push するスクリプト。

**重要:** このテンプレートは `clasp push` までを行う。ウェブアプリやライブラリの公開 URL には反映されない。push 完了後、`.clasp.json` は元に戻る。配布版の公開 URL に反映する場合は、GAS エディタで操作するか、dist 設定を適用した状態で `references/deploy.md` のバージョン付きデプロイを実行する。

**対象外・残留リスク:** 下記standaloneテンプレートの `clasp push --force`（Node.js の `execSync` 経由）は SKILL.md / `references/deploy.md` の push 入口一本化（`run_clasp_push.py`）の対象外。プロジェクト側で単独実行される script のためスキル絶対パスへの依存を持ち込まない設計。**このstandalone経路は named user 解決の対象外であり、テンプレート側で `.clasp-user` を扱う必要がある**。named user preflight の fail-closed 保護はこの経路には及ばないため、実行者側で認証状態を確認すること。

## 生成済み配布版の直接push

配布物の生成とmanifest確認が済んでいる場合は、SKILL.mdの認証・push前確認後に
`python <skill-home>/scripts/run_clasp_push.py --project .clasp.dist.json` を使える。
config親のnamed userを選び、`.clasp.json` を入れ替えずにpushする。
ここでは既存 `deploy-dist.sh` が行う生成・変換は代替しない。
下記standaloneテンプレートは既存project用として残す。
push後のparityも同じ `.clasp.dist.json` を指定する。

## 既存スクリプトを呼ぶ前の安全確認

既存の project-local `deploy-dist.sh` は、この文書のテンプレートと同じとは限らない。`DRY_RUN=1`を付けるだけでDRY_RUN対応を推測しない。

1. `rg --files`等で実在するスクリプトを確定し、本文を読む。
2. `DRY_RUN`分岐が、最初のファイルコピーや `clasp push` より前に終了することを確認する。
3. 対応を確認できなければ実行しない。安全策の追加は別の実装・レビューとして扱う。
4. `DRY_RUN=1`の出力にpush実行がなく、`.clasp.json`等の対象ファイルが変化していないことを確認してからlive pushを検討する。

`SKIP_CONFIRM=1` はdry-runではない。非対話環境でlive pushの確認を省略する指定なので、明示的に配布版pushが依頼された場合だけ使う。

### PowerShellからdry-runを呼ぶ専用wrapper

このwrapperは上記preflightを代替しない。DRY_RUN分岐が最初のファイルコピーや`clasp push`より前に終了すると確認できたscriptだけに使い、非準拠scriptは実行しない。

```powershell
function Invoke-DeployDistDryRun {
  [CmdletBinding()]
  param([Parameter(Mandatory)][string]$ScriptPath)

  $ResolvedScript = (Resolve-Path -LiteralPath $ScriptPath -ErrorAction Stop).Path
  $BashScript = $ResolvedScript.Replace('\', '/')
  $HadDryRun = Test-Path Env:DRY_RUN
  $PreviousDryRun = $env:DRY_RUN
  try {
    $env:DRY_RUN = '1'
    & bash $BashScript
    if ($LASTEXITCODE -ne 0) { throw 'deploy-dist dry-run failed' }
  } finally {
    if ($HadDryRun) {
      $env:DRY_RUN = $PreviousDryRun
    } else {
      Remove-Item Env:DRY_RUN -ErrorAction SilentlyContinue
    }
  }
}

Invoke-DeployDistDryRun -ScriptPath '.\deploy-dist.sh'
```

dry-runとlive pushは別のtool callにする。live pushは利用者から配布版pushを明示依頼された後だけ実行し、shell側の`timeout_ms=120000`以上を確保する。dry-runの失敗やtimeoutからlive pushへfallbackしない。live実行時も監査済みのscript pathを明示し、PowerShellから`.sh`を直接起動せず`bash`を付ける。

## 配布版のread-only remote parity

配布前にremoteとの一致確認が必要な場合は、`verify_remote_parity.py`へproject rootと`.clasp.dist.json`を明示する。このhelperはsystem tempへ専用cloneを作り、`.gs` / `.js`を同じ論理名として比較して終了時に削除する。projectの作業ツリーを変更しない。

```powershell
$ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
$Parity = Join-Path $ClaspSkillDir 'scripts/verify_remote_parity.py'
$ParityArgs = @('.', '--config', '.clasp.dist.json')
if (Test-Path -LiteralPath '.clasp-user') {
  $NamedUser = (Get-Content -LiteralPath '.clasp-user' -TotalCount 1).Trim()
  if ($NamedUser) { $ParityArgs += @('--user', $NamedUser) }
}
python $Parity @ParityArgs
if ($LASTEXITCODE -ne 0) { throw 'remote parity failed or drift was detected' }
```

named userのcloneが失敗した場合は同じnamed userの認証・権限を確認し、default accountへfallbackしない。JSONの`different` / `local_only` / `remote_only`が空のときだけ一致とする。この確認はread-onlyであり、失敗からpushやdeployへ進まない。

push対象fileの削除・renameを含む場合は、上記helperをpush後にも実行する。`remote_only`を含む不一致または非zero終了なら、remoteに旧fileが残っている可能性があるため完了扱いにしない。

## テンプレート

### 基本版（ライブラリ等、.clasp.json のスワップのみ）

```bash
#!/bin/bash
set -euo pipefail
# 配布版 project へ push
readonly SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

readonly BAK_FILE="$SCRIPT_DIR/.clasp.json.bak.$(date +%Y%m%d%H%M%S)"

copy_file() {
  node -e "const fs=require('fs');fs.copyFileSync(process.argv[1],process.argv[2])" "$1" "$2"
}

restore_file() {
  [ -f "$1" ] || return 0
  node -e "const fs=require('fs');fs.copyFileSync(process.argv[1],process.argv[2]);fs.unlinkSync(process.argv[1])" "$1" "$2"
}

cleanup() {
  restore_file "$BAK_FILE" "$SCRIPT_DIR/.clasp.json" || {
    echo "Error: failed to restore .clasp.json from $BAK_FILE" >&2
    exit 1
  }
}
on_signal() {
  trap - EXIT INT TERM HUP
  cleanup
  exit 1
}
trap cleanup EXIT
trap on_signal INT TERM HUP

[ -f "$SCRIPT_DIR/.clasp.dist.json" ] || { echo "Error: .clasp.dist.json not found in $SCRIPT_DIR" >&2; exit 1; }
[ -f "$SCRIPT_DIR/.clasp.json" ] || { echo "Error: .clasp.json not found in $SCRIPT_DIR" >&2; exit 1; }
echo "=== 配布版 project へ push します ==="
echo "scriptId: $(grep scriptId "$SCRIPT_DIR/.clasp.dist.json")"
if [[ "${DRY_RUN:-}" = "1" ]]; then
  echo "DRY_RUN=1: .clasp.dist.json を確認しました。clasp push は実行しません"
  exit 0
fi
if [[ "${SKIP_CONFIRM:-}" = "1" ]]; then
  echo "SKIP_CONFIRM=1: 確認をスキップします"
elif ! [[ -t 0 ]]; then
  echo "非対話モードです。続行するには SKIP_CONFIRM=1 を設定してください" >&2
  exit 1
else
  read -p "続行しますか? (y/N) " confirm
  [[ "$confirm" != "y" && "$confirm" != "Y" ]] && echo "キャンセルしました" && exit 0
fi

copy_file "$SCRIPT_DIR/.clasp.json" "$BAK_FILE"
copy_file "$SCRIPT_DIR/.clasp.dist.json" "$SCRIPT_DIR/.clasp.json"

# Git Bashではclaspの出力がキャプチャされない問題があるため、Node.js経由で実行
if cd "$SCRIPT_DIR" && node -e "const{execSync}=require('child_process');try{execSync('clasp push --force',{stdio:'inherit'})}catch(e){process.exit(e.status||1)}"; then
  echo "✅ 配布版 project への push 完了"
  echo ".clasp.json は元に戻ります。公開 URL に反映する場合は、GAS エディタまたは dist 設定を適用した状態でバージョン付きデプロイしてください"
  # 必要なら、ここに echo "📝 配布版スプレッドシートを日付付きでリネームしてね" を追加する
else
  echo "❌ clasp push 失敗。配布版 project への push は中断されました" >&2
  exit 1
fi
```

### 拡張版（appsscript.json のスワップも必要な場合）

バインドスクリプトで開発用/リリース用でライブラリ参照先が異なる場合など、`appsscript.json` もスワップが必要な場合:

```bash
#!/bin/bash
set -euo pipefail
# 配布版バインドスクリプトへ push
readonly SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

readonly BAK_CLASP="$SCRIPT_DIR/.clasp.json.bak.$(date +%Y%m%d%H%M%S)"
readonly BAK_APPS="$SCRIPT_DIR/appsscript.json.bak.$(date +%Y%m%d%H%M%S)"

copy_file() {
  node -e "const fs=require('fs');fs.copyFileSync(process.argv[1],process.argv[2])" "$1" "$2"
}

restore_file() {
  [ -f "$1" ] || return 0
  node -e "const fs=require('fs');fs.copyFileSync(process.argv[1],process.argv[2]);fs.unlinkSync(process.argv[1])" "$1" "$2"
}

cleanup() {
  # 片方が失敗しても両方を試す（先に exit すると残り一方が dist 版のまま残る）
  rc=0
  restore_file "$BAK_CLASP" "$SCRIPT_DIR/.clasp.json" || {
    echo "Error: failed to restore .clasp.json from $BAK_CLASP" >&2
    rc=1
  }
  restore_file "$BAK_APPS" "$SCRIPT_DIR/appsscript.json" || {
    echo "Error: failed to restore appsscript.json from $BAK_APPS" >&2
    rc=1
  }
  [ "$rc" -eq 0 ] || exit 1
}
on_signal() {
  trap - EXIT INT TERM HUP
  cleanup
  exit 1
}
trap cleanup EXIT
trap on_signal INT TERM HUP

[ -f "$SCRIPT_DIR/.clasp.dist.json" ] || { echo "Error: .clasp.dist.json not found in $SCRIPT_DIR" >&2; exit 1; }
[ -f "$SCRIPT_DIR/appsscript.dist.json" ] || { echo "Error: appsscript.dist.json not found in $SCRIPT_DIR" >&2; exit 1; }
[ -f "$SCRIPT_DIR/.clasp.json" ] || { echo "Error: .clasp.json not found in $SCRIPT_DIR" >&2; exit 1; }
[ -f "$SCRIPT_DIR/appsscript.json" ] || { echo "Error: appsscript.json not found in $SCRIPT_DIR" >&2; exit 1; }
echo "=== 配布版バインドスクリプトへ push します ==="
echo "scriptId: $(grep scriptId "$SCRIPT_DIR/.clasp.dist.json")"
if [[ "${DRY_RUN:-}" = "1" ]]; then
  echo "DRY_RUN=1: .clasp.dist.json と appsscript.dist.json を確認しました。clasp push は実行しません"
  exit 0
fi
if [[ "${SKIP_CONFIRM:-}" = "1" ]]; then
  echo "SKIP_CONFIRM=1: 確認をスキップします"
elif ! [[ -t 0 ]]; then
  echo "非対話モードです。続行するには SKIP_CONFIRM=1 を設定してください" >&2
  exit 1
else
  read -p "続行しますか? (y/N) " confirm
  [[ "$confirm" != "y" && "$confirm" != "Y" ]] && echo "キャンセルしました" && exit 0
fi

copy_file "$SCRIPT_DIR/.clasp.json" "$BAK_CLASP"
copy_file "$SCRIPT_DIR/.clasp.dist.json" "$SCRIPT_DIR/.clasp.json"
copy_file "$SCRIPT_DIR/appsscript.json" "$BAK_APPS"
copy_file "$SCRIPT_DIR/appsscript.dist.json" "$SCRIPT_DIR/appsscript.json"

# Git Bashではclaspの出力がキャプチャされない問題があるため、Node.js経由で実行
if cd "$SCRIPT_DIR" && node -e "const{execSync}=require('child_process');try{execSync('clasp push --force',{stdio:'inherit'})}catch(e){process.exit(e.status||1)}"; then
  echo "✅ 配布版バインドスクリプトへの push 完了"
  echo ".clasp.json は元に戻ります。公開 URL に反映する場合は、GAS エディタまたは dist 設定を適用した状態でバージョン付きデプロイしてください"
  # 必要なら、ここに echo "📝 配布版スプレッドシートを日付付きでリネームしてね" を追加する
else
  echo "❌ clasp push 失敗。配布版バインドスクリプトへの push は中断されました" >&2
  exit 1
fi
```

## 重要なポイント

| ポイント | 説明 |
|----------|------|
| `set -euo pipefail` | **必須。** エラー即停止 + 未定義変数検出 + パイプ失敗検出。これがないと `clasp push` が失敗しても「push 完了」と表示される |
| `readonly SCRIPT_DIR` | スクリプトの場所を不変で保持。`dirname` 解決失敗時は即終了 |
| `trap cleanup EXIT` + `trap on_signal INT TERM HUP` | 正常終了・エラー終了・Ctrl+C 等のシグナル終了時に `.bak` から元に戻す（SIGKILL のようにハンドラを設定できない強制終了では復元されない場合がある）。復元に失敗した場合は `cleanup` 内で `exit 1` し、スクリプト全体を非ゼロで終了する |
| `DRY_RUN=1` | 対象設定ファイルの存在と push 先を確認し、`clasp push` は実行しない |
| `clasp push` のエラーチェック | Node.js 経由の `clasp push --force` で成功/失敗を判定し、失敗時は明示的にエラーメッセージを表示して `exit 1` |
| 確認プロンプト | `read -p` で push 先を表示して確認。誤 push 防止 |
| リネームリマインダー | バインド先スプレッドシートの誤上書き防止やバージョン識別が必要な運用では、push 完了後に日付付きリネームを促す `echo` をプロジェクト固有で追加する |

## .gitignore に追加

`*.bak` ファイルが git に入らないようにする:

```
*.bak*
```
