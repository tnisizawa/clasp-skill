# 初回セットアップ（インストール〜動作確認）

clasp を初めて使うマシンでの準備手順。すでに `clasp login` 済みなら不要。

## 1. clasp のインストール

Node.js が必要（**v22.0.0 以上**。clasp 3.x 公式 README 準拠）。

```bash
node --version   # v22 以上であることを確認
npm install -g @google/clasp
clasp --version  # 例: 3.1.3
```

Node が古い場合は先に Node.js を更新する（nvm / インストーラ等、環境の流儀に合わせる）。

## 2. Google アカウントでログイン

```bash
clasp login
```

- ブラウザが開くので、GAS を使う Google アカウントで認証する
- 成功すると `~/.clasprc.json` に認証情報が保存される（**このファイルは秘密情報。git にコミットしない**）
- 別アカウントに切り替えたいときは `clasp logout` → `clasp login`

### 複数アカウントを使い分ける場合

他プロジェクトは default 認証のまま、特定プロジェクトだけ別アカウントを使いたい場合は named user を使う。

```bash
clasp --user 122 login
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
CLASP_CHECK="$CLASP_SKILL_DIR/scripts/check_clasp_result.py"
CLASP_OUTPUT="$(clasp --user 122 show-authorized-user 2>&1)"; CLASP_STATUS=$?
printf '%s\n' "$CLASP_OUTPUT"
printf '%s\n' "$CLASP_OUTPUT" | python "$CLASP_CHECK" auth "$CLASP_STATUS" || exit $?
CLASP_OUTPUT="$(clasp --user 122 list-scripts 2>&1)"; CLASP_STATUS=$?
printf '%s\n' "$CLASP_OUTPUT"
printf '%s\n' "$CLASP_OUTPUT" | python "$CLASP_CHECK" auth "$CLASP_STATUS" || exit $?
```

`clasp login` はOSの既定ブラウザを開く。特定のChromeプロファイルで認証する必要がある場合は、通常ログインで表示される `Authorize clasp by visiting this url:` のURLを、そのプロファイルのブラウザで開いて許可する。ローカルリダイレクトが通れば、元の `clasp --user <name> login` が完了する。

Codex / Playwright で特定プロファイルへ開く場合の流れ:

```powershell
clasp --user 122 login --redirect-port 51222
# 表示された https://accounts.google.com/... のURLを profile 122 で開く
# 例: Playwright などで、そのプロファイルのブラウザに認証URLを渡して開く
# login完了後は上記のshow-authorized-user + list-scripts preflightを再実行する
```

`show-authorized-user` や `clasp run` は、失敗本文を出しても exit 0 になる場合がある。認証確認は `check_clasp_result.py auth <exit-code>`、実行確認は `check_clasp_result.py run <exit-code>` に本文を渡す。
特に `Script function not found. Please make sure script is deployed as API executable.` は exit 0 でも実行失敗として拒否する。

新規関数を実行する前に、API executableの実行対象を選ぶ。通常の`clasp run`はdev版、オプション`--nondev`を付けた実行は固定deployment版を対象にする。pushだけでは固定deployment版へ反映されないため、次を確認してから実行する。

clasp 3.xでは通常の`clasp run`がHEADを対象にし、`--dev`は非対応。固定deploymentを明示するときだけ`--nondev`を使う。

1. 対象projectと関数名がローカルコード・push対象に含まれる。
2. dev版で確認するのか、固定deployment版で確認するのかを決める。
3. 固定deployment版なら、対象deploymentが新規関数を含むversionへ更新済みである。

未反映の場合も自動でdeployment更新しない。deployment更新は外部反映を伴う別操作として、対象deploymentと公開範囲を確認してから行う。

```bash
CLASP_OUTPUT="$(clasp --user 122 run myFunction 2>&1)"; CLASP_STATUS=$?
printf '%s\n' "$CLASP_OUTPUT"
printf '%s\n' "$CLASP_OUTPUT" | python "$CLASP_CHECK" run "$CLASP_STATUS" || exit $?
```

PowerShell では同じ判定を次の形で行う。

```powershell
$ClaspSkillDir = Join-Path $HOME '.claude/skills/clasp'
if (-not (Test-Path $ClaspSkillDir)) { $ClaspSkillDir = Join-Path $HOME '.codex/skills/clasp' }
$ClaspCheck = Join-Path $ClaspSkillDir 'scripts/check_clasp_result.py'
$ClaspOutput = (& clasp --user 122 run myFunction 2>&1 | Out-String)
$ClaspStatus = $LASTEXITCODE
$ClaspOutput
$ClaspOutput | python $ClaspCheck run $ClaspStatus
if ($LASTEXITCODE -ne 0) { throw 'clasp run verification failed' }
```

`check_clasp_result.py`が失敗にした後は、本文を秘密値なしで分類する。

named-user preflightに失敗した場合は、同じnamed userの再認証、Apps Script API、対象projectへの権限を確認する。default accountへfallbackしない。

- 関数名が見つからない: 対象projectと関数名、ローカルコードとpush対象を確認する。
- API executableが見つからない・設定不足: 対象deploymentとmanifestの`executionApi`設定を確認する。
- `clasp run` が失敗して再実行できない場合（副作用のある関数など）は、エラーの code/category だけを保持する診断 packet を残す。stderr 全文は秘密値を含み得るため保存しない。`clasp logs` 側の projectId 未設定で追えない場合は GAS UI の実行履歴で確認する。
- Permission denied等の実行権限エラー: 認証アカウントとAPI executableの実行権限を確認する。push まで成功しているのにここで落ちる場合は、認証が実行モードになっていない可能性が高い。「認証モードの使い分け」を見る。

診断だけを根拠に自動でpush・deploy・権限変更をしない。対象project、公開範囲、外部反映を確認し、必要な変更は利用者の依頼範囲へ戻す。

そのプロジェクトのルートに `.clasp-user` を作り、1行目に named user を書く。

```text
122
```

この状態では、`clasp` スキルは `clasp --user 122 ...` を使う。`.clasprc.json` は秘密情報だが、`.clasp-user` は `122` のような識別名だけなので、プロジェクトの運用設定としてコミットしてよい。

## 3. Apps Script API の有効化（つまずきポイント）

clasp からプロジェクトを操作するには、アカウントごとに Apps Script API を ON にする必要がある。

1. https://script.google.com/home/usersettings を開く
2. 「Google Apps Script API」を **ON** にする

これを忘れると、`clasp create` / `clasp clone` / `clasp push` などで次のエラーが出る:

```
User has not enabled the Apps Script API. Enable it by visiting
https://script.google.com/home/usersettings then retry.
```

→ 上記ページで ON にしてから、**数分待って**再実行する（反映に時間がかかることがある）。
  成功判定は手順4の `clasp list-scripts` が通ること。

## 4. 動作確認

```bash
clasp --version       # バージョンが表示されればインストール OK
clasp list-scripts    # 自分の GAS プロジェクト一覧が出ればログイン+API 有効化 OK
# 旧 alias: clasp list
```

`clasp list-scripts` が成功すれば準備完了。この判定は管理モード前提なので、実行モードの
認証で落ちても異常ではない（「認証モードの使い分け」を見る）。次は用途に応じて:

- 新規プロジェクトの接続・作成 → `references/init.md`
- コードのプッシュ → SKILL.md「push フロー」節

## 認証モードの使い分け

`clasp` の認証には用途の違う2モードがあり、1つの認証で両方はまかなえない。

**管理モード** — 通常の `clasp login` で取る。push / pull / clone / list-scripts / deploy に使う。
確認は `show-authorized-user` と `list-scripts` が通ること。

**実行モード** — `clasp login --use-project-scopes` で取る。`clasp run` に使う。
clasp 3.x の `login --help` は `--use-project-scopes` を
「Use the scopes from the current project manifest. Used only when authorizing access for
the run command.」と説明しており、**`run` の認可専用**。project manifest 側の scope で
認可し直すため、この token は clasp の管理 API に必要な scope を持たない。
確認は `clasp run <fn>` の出力を `check_clasp_result.py run <exit-code>` に通すこと。

```bash
clasp --user <実行用> login --use-project-scopes
```

named user を指定せずに `clasp login --use-project-scopes` を打つと、**default の認証を
実行モードで上書きする**。default を使っている他プロジェクトの管理操作まで落ちるので、
既に `.clasp-user` を置いて運用しているなら named user を明示する。

同じ named user（default 含む）では両方の scope を同時に持てない。実行モードで取り直すと
`list-scripts` が権限不足になり、管理操作へ戻るには通常 `login` で再認証することになる。
モードを行き来するたびに再認証が必要、という状態は正常な挙動で、認証が壊れたわけではない。

### 往復を避けるなら named user を分ける

`.clasprc.json` は named user ごとに独立した認証情報を持つ。管理用と実行用を別の named user
にしておけば、どちらの scope も保持したまま使い分けられるはず。ただし実行用を作った直後に、
管理用がまだ生きていることを一度確認しておく（下の最後の行）。ここが通らない環境では
分離を諦めて、モードごとに `login` をやり直す。

```bash
clasp --user 122 login                          # 管理用
clasp --user 122-run login --use-project-scopes # 実行用
clasp --user 122 push
clasp --user 122-run run myFunction
clasp --user 122 list-scripts                   # 分離できているかの確認（通れば OK）
```

`.clasp-user` は1行1名で以降の全コマンドに効くため、そこには**管理用**を書く。実行時だけ
`--user <実行用>` を明示する。実行用 named user で `list-scripts` が権限不足になるのは
想定どおりで、異常ではない。
