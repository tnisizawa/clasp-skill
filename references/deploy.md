# バージョン付きデプロイ（deploy）

`clasp push` は HEAD（開発用）にコードを反映するだけ。公開 URL に反映するにはバージョン付きデプロイが必要。

## ウェブアプリを更新するときのチェックリスト

このチェックリストは**既存ウェブアプリの更新時だけ**使う。公開 URL を失うと、そこを参照する全ての呼び出し元が停止する。

1. [作業ツリーを汚さずリモートとの差分を確認する](pull.md#作業ツリーを汚さずリモートとの差分を確認する)
2. [本番デプロイ ID を同定する](#本番デプロイ-id-を同定する)
3. [更新前の状態を確認する](#更新前の状態を確認する)
4. [push前に公開版のmanifestと照合する](#push前に公開版のmanifestと照合する)
5. [既存ウェブアプリを更新する](#ウェブアプリのデプロイ)
6. [更新後に同じ ID と URL を検証する](#更新後に同じ-id-と-url-を検証する)

## 最重要: デプロイ種別による手順の違い

既存デプロイに新しいバージョンを反映する更新は CLI で行える。初回ウェブアプリ作成、実行ユーザー、アクセス権限の変更は GAS UI で行う。ウェブアプリは更新後に既存 URL を開いて必ず動作確認する。

| デプロイ種別 | CLI で更新可能？ | 備考 |
|-------------|-------------------------|------|
| **ライブラリ** | ✅ 可能 | `clasp deploy -i` で安全に更新できる |
| **ウェブアプリ** | ✅ 可能 | 既存デプロイは `clasp update-deployment` または `clasp deploy -i` で更新。初回作成・権限変更は GAS UI。更新後確認必須 |

## デプロイ前の確認フロー（必須）

デプロイを依頼された時は、**必ず以下を確認してから手順を選ぶ:**

1. **doGet / doPost 関数があるか？** → あればウェブアプリの可能性が高い
2. **ユーザーに確認**: 「このプロジェクトはウェブアプリですか？ライブラリですか？」
3. 種別に応じて以下の手順を選ぶ

## 本番デプロイ ID を同定する

この節は**既存ウェブアプリの更新時だけ**使う。`clasp list-deployments` の説明だけで本番を推測しない。

1. GAS プロジェクト内に限定せず、公開 URL を持つ管理対象の呼び出し元 root（Cloudflare Worker、Chrome 拡張、Webhook 設定など）を先に列挙する。
2. 列挙した root ごとに `rg 'AKfycb' <root>` を実行し、URL に埋め込まれた ID を確認する。管理外の外部設定は、ユーザーが示した正本と照合する。
3. 検出した ID が `clasp list-deployments` に存在し、全ての呼び出し元が同じ ID を指すことを確認する。

README や手順書の例示 URL が混ざると誤同定する。実 deployment ID は `AKfyc` 始まりの長いトークンなので、抽出は `rg -o 'AKfyc[A-Za-z0-9_-]{20,}'` で取り、抽出後の値が完全に ID のみかは `^AKfyc[A-Za-z0-9_-]{20,}$` で検証する。

検索結果が0件、複数の ID を検出、root を検索不能、または一覧と不一致のときは更新を停止する。実 ID や公開 URL はログ・レビュー成果物・計画へ転記しない。

## GAS UI を開くのはどんな時か

既存ウェブアプリのコード更新では開かない。CLI で既存デプロイ ID を更新する。

GAS UI が必要なのは、初回ウェブアプリ作成、実行ユーザーの変更、アクセス権限の変更だけ。「デプロイを管理」画面で削除・アーカイブすると本番 URL を失うため、コード更新の目的ではこの画面を開かない。

## デプロイ系コマンドの named user 解決

`list-deployments` / `update-deployment` / `deploy` / `create-version` / `list-versions` / `undeploy` を素の `clasp <cmd>` で呼ぶと `.clasp-user` の named user を無視し、default account で実行される（push 側は `run_clasp_push.py` で解決済みだがデプロイ系は別途必要）。下の手順は pull.md と同じ形の fail-closed 解決を先に行い、`clasp "${CLASP_USER_ARGS[@]}" <cmd>` の形で呼ぶ（`# 旧 alias: ...` 行も同様に挟む）。

```bash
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
```

```powershell
$ClaspUserArgs = @()
if (Test-Path -LiteralPath .clasp-user) {
  $ClaspUser = (Get-Content -LiteralPath .clasp-user -TotalCount 1).Trim()
  if ($ClaspUser) {
    $ClaspUserArgs = @('--user', $ClaspUser)
  } else {
    throw '.clasp-user exists but is empty; refusing to fall back to default account'
  }
}
```

## Windowsで説明文を安全に渡す

空白を含むdescriptionは、PowerShellの引数配列で直接`clasp`へ渡す。説明文をcommand文字列へ連結しない。先に「デプロイ系コマンドの named user 解決」節（PowerShell）で`$ClaspUserArgs`を作ってから実行する。

```powershell
$ClaspArgs = $ClaspUserArgs + @('update-deployment', $DeploymentId, '-d', $Description)
& clasp @ClaspArgs
if ($LASTEXITCODE -ne 0) { throw 'clasp deployment update failed' }
```

`create-version`や`deploy`でも同じ境界を使う。WindowsではNodeのshell wrapperを挟まず、PowerShellから直接配列で起動する。`shell: true`と単一command文字列の組み合わせでは、引用符を付けたつもりでもWindows shellがdescriptionを再分割し得るため使用しない。

## ライブラリのデプロイ

CLI で完結できる。

```bash
# 1. コードをプッシュ（SKILL.md の手順を参照: run_clasp_push.py 経由で実行）
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
# named user は run_clasp_push.py が .clasp.json のあるディレクトリの .clasp-user から解決する
# （cwd がサブディレクトリでも解決される。ただし §0 preflight は cwd 直下しか見ないため、push は必ずプロジェクトルートを cwd にして実行する）
python "$CLASP_SKILL_DIR/scripts/run_clasp_push.py"

# 先に「デプロイ系コマンドの named user 解決」を実行する
# 2. デプロイ一覧を確認
clasp "${CLASP_USER_ARGS[@]}" list-deployments
# 旧 alias: clasp deployments

# 3. 既存デプロイメントを更新（URLを維持）
clasp "${CLASP_USER_ARGS[@]}" update-deployment "デプロイメントID" -d "変更内容"
# 旧 alias: clasp deploy -i "デプロイメントID" -d "変更内容"

# または新規デプロイ
clasp "${CLASP_USER_ARGS[@]}" deploy -d "説明"
```

## 更新前の状態を確認する

この節は**既存ウェブアプリの更新時だけ**使う。本番デプロイ ID の同定後、`clasp list-deployments` を実行し、次を更新後の比較基準として同じ作業セッション内で確認する。

- デプロイ件数
- 本番 ID
- 現在のバージョン番号

実 ID や公開 URL はファイルへ保存せず、ログ・レビュー成果物・計画にも転記しない。比較基準を確認できなければ更新へ進まない。

## push前に公開版のmanifestと照合する

既存の公開ウェブアプリをコード更新するときは、`run_clasp_push.py` / `clasp push` **より前**に行う。初回公開と開発用 `@HEAD` は対象外。本番の更新依頼を、版番号を取得できないという理由で対象外へ読み替えない。

1. pushで使う選択configの `scriptId` と `rootDir` から、対象projectとローカル `appsscript.json` を確定する。認証も同じnamed userを使う。
2. 同定済みの**更新対象deployment**の現在の `versionNumber` を確認し、Apps Script API `projects.getContent` の `versionNumber` に明示して取得する。応答の `files` から `name=appsscript` / `type=JSON` の `source` をJSONとして読む。版指定なしのHEAD取得、一時pull、別deploymentのmanifestでは代用しない。
3. 公開版・ローカルの両方に `webapp` オブジェクトと空でない `access` / `executeAs` があり、両値が一致することを確認する。公開版からローカルへ戻す必要があるときは、`webapp` 節だけを復元する差分を確認してから適用し、TZ・scopeなど他のキーを保持して再照合する。
4. 欠落、不一致、不正JSON、版番号不明、取得失敗なら `push`・`create-version`・`update-deployment` へ進まない。API未有効化・権限不足も取得失敗として原因を報告する。実行ユーザー・アクセス権を意図して変える場合は、利用者の明示承認を得て既存のGAS UI経路へ分ける。不一致を成功扱いにはしない。
5. 照合後にconfig・manifest・対象deploymentの版が変わったら、push前に再取得・再照合する。APIトークン、実ID、URL、content全文は共有ログ・計画・レビュー成果物へ保存しない。

`webapp` が欠けたmanifestで版を作ると、既存IDを維持して更新しても公開URLが404になることがある。IDの維持だけでは保全できないため、更新後の同じID・URLによる動作確認も省かない。

仕様: [projects.getContent](https://developers.google.com/apps-script/api/reference/rest/v1/projects/getContent) / [Webapp manifest](https://developers.google.com/apps-script/manifest/web-app-api-executable)。

## ウェブアプリのデプロイ

既存のウェブアプリ URL に新しいコードバージョンを反映するだけなら CLI で更新できる。実行ユーザー・アクセス権限などのウェブアプリ設定を変える場合は GAS UI から操作する。

### 手順

先に上の「push前に公開版のmanifestと照合する」を完了する。未照合のまま次のコード例を実行しない。

```bash
# 1. コードをプッシュ（SKILL.md の手順と同じく run_clasp_push.py 経由）
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
# named user は run_clasp_push.py が .clasp.json のあるディレクトリの .clasp-user から解決する
# （cwd がサブディレクトリでも解決される。ただし §0 preflight は cwd 直下しか見ないため、push は必ずプロジェクトルートを cwd にして実行する）
python "$CLASP_SKILL_DIR/scripts/run_clasp_push.py"

# 先に「デプロイ系コマンドの named user 解決」を実行する
# 2. デプロイ一覧を確認
clasp "${CLASP_USER_ARGS[@]}" list-deployments

# 3. 既存ウェブアプリデプロイを更新（URLを維持）
clasp "${CLASP_USER_ARGS[@]}" update-deployment "デプロイメントID" -d "変更内容"

# 4. 既存の公開 URL を開いて動作確認
```

`update-deployment` が使えない古い clasp では、alias として `clasp deploy -i "デプロイメントID" -d "変更内容"` を使う。
`clasp` 3.1.3 では、バージョン番号を省略すると新バージョンを作成してから指定 deploymentId を更新する。

## 更新後に同じ ID と URL を検証する

この節は**既存ウェブアプリの更新時だけ**使う。更新直後に `clasp list-deployments` を再実行し、更新前の比較基準と照合する。

- デプロイ件数が増えていない
- 本番 ID が変わっていない
- バージョン番号が上がっている
- 既存の公開 URL で期待する動作を確認できる

どれか1つでも満たさない場合は追加の更新を止め、[ロールバック](#ロールバック旧バージョンへ戻す)へ進む。実 ID や公開 URL はログ・レビュー成果物へ保存しない。

### 初回ウェブアプリデプロイ

1. **「デプロイ」→「新しいデプロイ」**
2. 歯車アイコン → **「ウェブアプリ」** を選択
3. 設定（公開範囲は用途に応じて確認する）:
   - **次のユーザーとして実行**: 通常は「自分」。プロジェクトの運用方針に合わせる
   - **アクセスできるユーザー**: 「自分のみ」「ドメイン内」「全員」などから選ぶ。外部公開が必要な場合だけ「全員」にする
4. **「デプロイ」** をクリック

## 同一プロジェクトで dev / prod を分離運用する

1 つの GAS プロジェクトに「開発版 = @HEAD デプロイ」「本番版 = バージョン固定デプロイ」を並行して持たせるパターン。プロジェクト自体を dev / prod で分ける方式（`deploy-dist.md`）とは別で、scriptId は 1 つのまま公開 URL を 2 系統に分けたい場合に使う。

**構成:**

| 種別 | Deployment 特性 | 挙動 |
| --- | --- | --- |
| 開発版 | `@HEAD` | `clasp push` した瞬間に反映。作業中の URL |
| 本番版 | バージョン番号固定 (`@n`) | `clasp create-version` → `clasp update-deployment -V <n>` した瞬間だけ反映 |

**dev で確認 → prod へ昇格する手順:**

```bash
# 1. push すると @HEAD デプロイ (= 開発版) だけが即反映される（run_clasp_push.py 経由）
CLASP_SKILL_DIR="$HOME/.claude/skills/clasp"
[ -d "$CLASP_SKILL_DIR" ] || CLASP_SKILL_DIR="$HOME/.codex/skills/clasp"
# named user は run_clasp_push.py が .clasp.json のあるディレクトリの .clasp-user から解決する
# （cwd がサブディレクトリでも解決される。ただし §0 preflight は cwd 直下しか見ないため、push は必ずプロジェクトルートを cwd にして実行する）
python "$CLASP_SKILL_DIR/scripts/run_clasp_push.py"

# 先に「デプロイ系コマンドの named user 解決」を実行する
# 2. 開発版 URL で動作確認する (list-deployments で "@HEAD" と表示される方の ID)
clasp "${CLASP_USER_ARGS[@]}" list-deployments

# 3. OK なら新バージョンを作る
clasp "${CLASP_USER_ARGS[@]}" create-version "変更内容の説明"
# → "Created version N"

# 4. 本番版 Deployment ID を新バージョンへ向け直す (URL は変わらない)
clasp "${CLASP_USER_ARGS[@]}" update-deployment -V <新版番号> -d "変更内容の説明" <本番Deployment ID>
```

`update-deployment` 直後に `list-deployments` が旧versionを返すことがある（反映遅延）。deploy 出力の version を保存し、読み戻しは数秒おきに再試行して**対象 Deployment ID が保存した新版番号と一致する**まで待つ。別の version が返り続ける場合は停止する（誤った Deployment ID や並行更新の可能性）。旧versionのままを「失敗」と判定して再 deploy しない。

`list-deployments --json` 等の clasp JSON 出力には先頭・末尾に非JSONテキストが混じることがある。`ConvertFrom-Json` の前に最外層の JSON 部分だけを取り出す（括弧が無い場合の `-1` 例外を避けるため `Substring` ではなく regex で: `if ($raw -match '(?s)\[.*\]') { $raw = $Matches[0] }`）。

**混同しやすい罠:**

- `clasp push` は「コードを @HEAD に置く」だけ。バージョン固定デプロイ（本番）は勝手には更新されない。**push しただけで本番が反映された気になる事故が起きやすい**
- 本番 Deployment ID を **ローテートしない** こと（`clasp undeploy` して新規作成すると URL が変わる）。必ず既存 ID の中身を `update-deployment` で差し替える
- どの Deployment ID が dev / prod なのかは `list-deployments` の出力（`@HEAD` か `@n - <説明>`）だけでは事故を招きやすいので、プロジェクト側の docs に対応表を書いておく

## ロールバック（旧バージョンへ戻す）

デプロイ後に問題が見つかったとき、既存の URL を維持したまま旧バージョンへ戻せる。

```bash
# 先に「デプロイ系コマンドの named user 解決」を実行する
# 1. バージョン一覧を確認（戻し先のバージョン番号を決める）
clasp "${CLASP_USER_ARGS[@]}" list-versions
# 旧 alias: clasp versions

# 2. デプロイ一覧から対象のデプロイメントIDを確認
clasp "${CLASP_USER_ARGS[@]}" list-deployments

# 3. 既存デプロイメントを旧バージョンに向け直す（URLは変わらない）
clasp "${CLASP_USER_ARGS[@]}" update-deployment -V <旧バージョン番号> -d "rollback to vN" "デプロイメントID"
```

- `update-deployment` は「既存デプロイを指定バージョンへ更新」になる（clasp 3.1.3 で確認）。古い clasp では alias として `clasp deploy -V <n> -i "<id>"` を使う
- デプロイメントIDを忘れると**新規デプロイが作られて URL が変わる**ので注意
- ウェブアプリの場合、戻した後も**公開 URL を開いて動作確認必須**（更新時と同じ運用ルール）
- 戻し先のバージョンが存在しない（バージョン未作成のままデプロイしていた）場合は、`clasp create-version`（旧 alias: `clasp version`）で現状を固めてから運用を見直す

## 不要なデプロイの削除

```bash
# 先に「デプロイ系コマンドの named user 解決」を実行する
clasp "${CLASP_USER_ARGS[@]}" undeploy "デプロイメントID"
```

本番デプロイ ID には実行しない。削除対象が呼び出し元から参照されていないことを別途確認できた場合だけ使う。

**注意:** `@HEAD` は削除できない。

## 注意事項

| 項目 | 説明 |
|------|------|
| push だけでは反映されない | 公開URLに反映するには push 後にデプロイが必要 |
| 初回ウェブアプリ作成はGUI | 実行ユーザー・アクセスできるユーザーを設定するため GAS UI で作成する |
| `-i` / deploymentId を忘れると新規デプロイになる | 既存 URL を維持したい場合は必ず既存デプロイメントIDを指定する |
| `@HEAD` は開発用 | `@HEAD` の URL（`/dev` で終わる）はテスト専用。本番には使わない |
| 権限変更はGUI | 「実行ユーザー」「アクセスできるユーザー」の変更はApps Scriptエディタからのみ可能 |
