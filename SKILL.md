---
name: clasp
description: "GASデプロイ。clasp push / deploy / clone / create / logs。GASプロジェクトの初期化・プッシュ・Webアプリ/ライブラリデプロイ・ログ取得。"
metadata:
  type: run
---

# Clasp（GAS プロジェクト管理）

Google Apps Script を CLI から操作するスキル。

## リファレンス索引

用途に応じて該当ファイルを Read する。

| やりたいこと | 参照先 |
|---|---|
| PowerShellでmanifest・scopeを事前確認 | `references/powershell-preflight.md` |
| **コードをプッシュしたい** | [通常 push の手順](references/push.md) |
| 初めて使う・インストール・`clasp login` | `references/setup.md` |
| GASプロジェクトと接続する（初回接続・ケースA/B 判定） | `references/init.md` |
| Web エディタの変更を取り込む（`clasp pull`・日常同期） | `references/pull.md` |
| マルチ環境（開発/リリース）の配布版 push（scriptId ごとプロジェクト分離） | `references/deploy-dist.md` |
| デプロイ・ロールバック・バージョン戻し（ライブラリ・ウェブアプリ） | `references/deploy.md` |
| ⚠️ ウェブアプリを更新する（慎重モード） | `references/deploy.md`「ウェブアプリを更新するときのチェックリスト」節 |
| 同一プロジェクトで dev(@HEAD) と prod(バージョン固定) を分離運用 | `references/deploy.md`「同一プロジェクトで dev / prod を分離運用する」節 |
| GAS ウェブアプリの iframe 問題・画像表示 | `references/webapp.md` |
| `clasp logs` で実行ログを取得 | `references/logs.md` |

---

## push の入口

[通常 push の手順](references/push.md) に沿って、対象環境と config を確定する。選択 config と同じ認証で `appsscript.json`・`.claspignore`・push 対象を確認してから `run_clasp_push.py` を使う。公開ウェブアプリの更新は、先に [公開版 manifest の照合](references/deploy.md#push前に公開版のmanifestと照合する) を済ませる。ファイルを削除・改名した場合は push 後に `verify_remote_parity.py` でリモートとの一致を確認する。

## デプロイ種別の判定（必須）

**デプロイを依頼されたら、必ず種別を判定してから手順を選ぶ。**

| 種別 | 判定ヒント | 更新手順 |
|------|-----------|---------|
| **ライブラリ** | `doGet`/`doPost` なし | `clasp deploy -i <id>` で CLI 更新可 → `references/deploy.md` |
| **ウェブアプリ** | `doGet`/`doPost` あり | 既存デプロイは CLI 更新可。`references/deploy.md`「ウェブアプリを更新するときのチェックリスト」に従い、更新後に既存 URL を動作確認 |

**初回ウェブアプリ作成、実行ユーザー、アクセス権限の変更は GAS UI で行う。** 既存 URL に新しいコードバージョンを反映するだけなら `clasp update-deployment <id>` または `clasp deploy -i <id>` を使えるが、更新後は必ず公開 URL を開いて確認する。
