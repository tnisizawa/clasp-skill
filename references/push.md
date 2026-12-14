# clasp push の手順

通常 push の認証、manifest、対象ファイル、push 後の確認をこの順で進める。

### 前提
- `.clasp.json` が存在すること
- `clasp` がインストールされていること

### 0. プロジェクトローカルの clasp user 確認

先に対象環境を確定し、選択configの親を作業ディレクトリにする。以下の例は同じ親の `.clasp-user` を使い、認証の生出力を表示せず成功可否を検証する。対象オーナーとの一致は自動判定しないため、照合が必要な場合は期待するアカウントと認証応答を変数内で別途比較し、一致したかどうかだけを表示する。

プロジェクトルートに `.clasp-user` がある場合、その1行目を clasp の named user として使う。以後の `clasp` コマンドはすべて `--user <値>` を付ける。これにより、他プロジェクトは default 認証のまま、このプロジェクトだけ別アカウントで操作できる。

```bash
CLASP_USER_ARGS=()
if [ -f .clasp-user ]; then
  CLASP_USER="$(head -n 1 .clasp-user | tr -d '\r\n' | xargs)"
  if [ -n "$CLASP_USER" ]; then
    CLASP_USER_ARGS=(--user "$CLASP_USER")
    CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
    [ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
    CLASP_CHECK="$CLASP_SKILL_DIR/scripts/check_clasp_result.py"
    CLASP_OUTPUT="$(clasp "${CLASP_USER_ARGS[@]}" show-authorized-user 2>&1)"; CLASP_STATUS=$?
    printf '%s\n' "$CLASP_OUTPUT" | python "$CLASP_CHECK" auth "$CLASP_STATUS" || exit $?

    # show-authorized-user はエラー本文でも exit 0 のことがあるため、API probe も通す
    CLASP_OUTPUT="$(clasp "${CLASP_USER_ARGS[@]}" list-scripts 2>&1)"; CLASP_STATUS=$?
    printf '%s\n' "$CLASP_OUTPUT" | python "$CLASP_CHECK" auth "$CLASP_STATUS" || exit $?
  else
    echo "Error: .clasp-user exists but is empty; refusing to fall back to default account" >&2
    exit 1
  fi
fi
```

PowerShell では同じ確認を次で行う。

```powershell
$ClaspUserArgs = @()
if (Test-Path .clasp-user) {
  $ClaspUser = (Get-Content .clasp-user -TotalCount 1).Trim()
  if ($ClaspUser) {
    $ClaspUserArgs = @("--user", $ClaspUser)
    $ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
    if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
    $ClaspCheck = Join-Path $ClaspSkillDir 'scripts/check_clasp_result.py'
    $ClaspOutput = (& clasp @ClaspUserArgs show-authorized-user 2>&1 | Out-String)
    $ClaspStatus = $LASTEXITCODE
    $ClaspOutput | python $ClaspCheck auth $ClaspStatus
    if ($LASTEXITCODE -ne 0) { throw 'clasp named-user preflight failed' }

    # show-authorized-user はエラー本文でも exit 0 のことがあるため、API probe も通す
    $ClaspOutput = (& clasp @ClaspUserArgs list-scripts 2>&1 | Out-String)
    $ClaspStatus = $LASTEXITCODE
    $ClaspOutput | python $ClaspCheck auth $ClaspStatus
    if ($LASTEXITCODE -ne 0) { throw 'clasp named-user preflight failed' }
  } else {
    throw '.clasp-user exists but is empty; refusing to fall back to default account'
  }
}
```

- `.clasp-user` は `122` などのローカル識別名だけを書く。OAuth token ではない。
- `show-authorized-user` の表示アカウントが対象のGAS/Spreadsheetオーナーと違う場合は、push/deploy/pull を実行しない。
- 未ログインなら `clasp --user <値> login` でその named user を作る。詳細は `setup.md`。
- この preflight（`list-scripts` が通ること）は**管理モード**の認証を前提にしている。`clasp run` 用に `login --use-project-scopes` で取り直した認証では落ちるが、それは認証が壊れたのではなくモード違い。使い分けは `setup.md`「認証モードの使い分け」。
- named-user の確認は `check_clasp_result.py auth <exit-code>`、`clasp run` の動作確認は `check_clasp_result.py run <exit-code>` に標準出力を渡し、終了コードだけでなくエラー本文も失敗扱いにする。具体例は `setup.md`。
- `clasp login` が既定Chromeプロファイルで開いてしまう環境では、表示された認証URLを対象のChromeプロファイルで開く。profile指定が必要なログイン手順は `setup.md` を参照する。

### 1. `appsscript.json` の確認・作成

clasp の各コマンド（status/pull/push等）は、選択した config の親を作業ディレクトリにして実行する。`--project` を省略する通常運用では、そのディレクトリに `.clasp.json` が必要。
先に選択した config を読み、`rootDir` から manifest の実在位置を決める。

```bash
[ -f .clasp.json ] || { echo "Error: .clasp.json not found" >&2; exit 1; }
ROOT_DIR="$(node -e "const c=require('./.clasp.json');process.stdout.write(c.rootDir||'.')")"
MANIFEST_PATH="$ROOT_DIR/appsscript.json"
[ -f "$MANIFEST_PATH" ] || { echo "Error: manifest not found: $MANIFEST_PATH" >&2; exit 1; }
```

```powershell
if (-not (Test-Path .clasp.json)) { throw '.clasp.json not found' }
$ClaspConfig = Get-Content .clasp.json -Raw | ConvertFrom-Json
$RootDir = if ($ClaspConfig.rootDir) { [string]$ClaspConfig.rootDir } else { '.' }
$ManifestPath = Join-Path $RootDir 'appsscript.json'
if (-not (Test-Path -LiteralPath $ManifestPath)) { throw "manifest not found: $ManifestPath" }
```

新規接続でmanifestをまだ作成していない場合だけ、先に [初回接続のケース判定](init.md)を行う。既存manifestなら解決した`MANIFEST_PATH` / `$ManifestPath`でスコープの過不足をチェックする。

```json
{
  "timeZone": "Asia/Tokyo",
  "dependencies": {},
  "exceptionLogging": "STACKDRIVER",
  "runtimeVersion": "V8",
  "oauthScopes": [
    "https://www.googleapis.com/auth/spreadsheets"
  ]
}
```

**プロジェクトに必要なスコープのみ追加する。** 実際には `https://www.googleapis.com/auth/` プレフィックスを付ける。

**よく使う権限一覧:**
| 権限 | 用途 |
|------|------|
| `gmail.readonly` | Gmail の読み取り |
| `gmail.send` | メール送信 |
| `drive` | Google Drive 操作 |
| `documents` | Google Docs 操作 |
| `spreadsheets` | スプレッドシート操作 |
| `forms` | Google Forms の作成・編集 |
| `calendar` | Google Calendar 操作 |
| `script.scriptapp` | トリガー設定 |
| `script.external_request` | UrlFetchApp（外部 API 呼び出し） |
| `script.container.ui` | UI ダイアログ・サイドバー表示 |

### 2. `.clasp.json` の確認

`ls .clasp*.json` で候補を確認する。依頼で環境が特定できる場合はその設定を使い、
特定できない場合だけ利用者へ確認する。選択configを `run_clasp_push.py --project <file>`
に渡す。`.clasp.json` の入替・復元・バックアップ削除は不要。

前段のmanifest確認も同じ選択configで行う。PowerShellの選択configに対応する確認は
[PowerShell での事前確認](powershell-preflight.md) を使う。既定以外では前段のmanifest確認コマンド内の `.clasp.json` という引数を選択configのpathに読み替える。

### 2.5. `.claspignore` の確認（push 対象の除外）

`.claspignore` は push 対象から外すファイルを指定する（`.gitignore` と似た書式）。

**`.claspignore` が無い場合のデフォルト挙動（clasp 3.x）**: いったん全ファイルを無視し、
`rootDir` 配下の `appsscript.json` / `.gs` / `.js` / `.ts` / `.html` だけを push 対象にする。
さらに `.git/**` と `node_modules/**` は常に除外される。
→ つまり**素の JS/HTML プロジェクトなら無くても実害は出にくい**が、対象を明示したい場合は作る。
**カスタム `.claspignore` を置くと、この既定除外ごと丸ごと置き換わる**（追加ではなく上書き）。`node_modules/**` 等が必要なら自分で明示的に書く。

典型例（ドキュメント・テストを push しない）:

```
*.md
node_modules/**
tests/**
```

push 対象の事前確認は `clasp --project <選択config> show-file-status`（旧 alias: `clasp status`）。pushと同じconfigを指定し、named user使用時は同じ `--user` も付ける。

### 3. `clasp push` 実行

既存の公開ウェブアプリを更新するpushでは、先に [公開版manifestの照合](deploy.md#push前に公開版のmanifestと照合する) を完了する。`webapp` の欠落・公開版との不一致・取得失敗があればpushしない。

`run_clasp_push.py` 経由で実行する。初回はhelperの `--help` と `clasp --help` を確認する。
選択configの親をcwdにし、各tool callで同じconfigを指定する。`--project` 省略時は従来の
`.clasp.json` 探索を維持する。指定時のnamed userはconfig親の `.clasp-user` だけから読み、
明示 `--user` が優先する。UTF-8出力と終了コード・エラー本文の検証はhelperが行う。

```bash
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
# 承認済みの環境のconfigへ置き換える
python "$CLASP_SKILL_DIR/scripts/run_clasp_push.py" --project .clasp.json
```

```powershell
$ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
# 承認済みの環境のconfigへ置き換える
python (Join-Path $ClaspSkillDir 'scripts/run_clasp_push.py') --project '.clasp.json'
if ($LASTEXITCODE -ne 0) { throw 'clasp push failed' }
```

### 確認ポイント
- 末尾ピリオド1〜2個の `Pushed no files.` / `Pushed one file.` / `Pushed N files.` / `Pushed N files at HH:MM:SS.` / `Script is already up to date.` のいずれかが出れば成功
- `run_clasp_push.py` がこの判定を行うので、検証失敗が報告されたときだけ内容を確認する
- push対象fileの削除・renameを含む通常pushでは、push後に`verify_remote_parity.py . --config <選択config>`を実行し、pushに使った同じconfigを指定する（named user使用時は同じ`--user`を付ける）。配布版は`deploy-dist.md`の`.clasp.dist.json`例を使う。`remote_only`を含む不一致または非zero終了なら完了扱いにしない。`remote_only` が残る場合は、対象fileを一時的に1byte変更してpush→正しい内容へ戻してpushし、再度parityを確認する（clasp が no-op と誤認する既知挙動への対処）
- エラー時は内容を確認して修正を試みる
- `appsscript.json` の `timeZone` がプロジェクトの正 TZ のままか確認（`clasp pull`/`create` で滞在地の TZ に汚染されることがある）

### OAuth スコープ不足エラー

新しい GAS API（FormApp, DriveApp 等）を使うコードを追加した場合、`oauthScopes` に対応する権限を追加しないと実行時エラーになる。

```
Exception: 指定された権限では FormApp.create を呼び出すことができません。
必要な権限: https://www.googleapis.com/auth/forms
```

**対処:**
1. `appsscript.json` の `oauthScopes` に不足しているスコープを追加（上記権限一覧を参照）
2. `clasp push` で反映
3. ユーザーが GAS エディタまたはスプレッドシートから関数を実行すると、権限の再承認ダイアログが表示される

### リマインダー（バインドスクリプトのみ）

`clasp push` 成功後、push 先がバインドスクリプト（スプレッドシートに紐づくプロジェクト）の場合、スプレッドシート名を日付付きにリネームするようリマインダーを表示する。

- 開発版: 「📝 開発版スプレッドシートを「{プロジェクト名}_開発版_YYYYMMDD」にリネームしてね！」
- 配布版: バインド先スプレッドシートの誤上書き防止やバージョン識別が必要な運用では、`deploy-dist.sh` テンプレート内のコメント位置に日付付きリネームのリマインダー echo を追加する
