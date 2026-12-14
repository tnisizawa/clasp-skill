# ログ取得（clasp logs）

GAS の `console.log` / `console.error` の出力を CLI から取得できる。

## 前提条件

1. **GCP プロジェクトとの紐づけ** が必要（デフォルトの自動管理プロジェクトでは不可）
2. GCP で **Cloud Logging API** が有効であること
3. `.clasp.json` に `"projectId"` が設定されていること

## GCP未設定で実行の成否だけを確認する

`clasp logs` がGCP未設定で使えない場合は、既存の `.clasp.json` の `scriptId` に対応する Apps Script の「実行数」画面を読む。入口は `https://script.google.com/home/projects/<scriptId>/executions`。ブラウザ操作は playwright スキルに従う。

対象プロジェクト、関数、実行の種類、開始時刻、状態を照合する。表示時刻のタイムゾーンを確認し、PCのタイムゾーンと異なる可能性も含めてオフセットを記録する。履歴に対象が見つからない場合は成功と推測しない。

これは実行状態の確認であり、Cloud Logging の本文取得を代替するものではない。「完了」だけでメール送信など後続処理の成果まで成功したと断定せず、必要な成果を別途確認する。状態を見るためだけにGCPプロジェクトの紐づけや権限を変更しない。

## セットアップ手順

### 1. GCP プロジェクト作成
[GCP コンソール](https://console.cloud.google.com/projectcreate) で新規プロジェクトを作成（例: `my-gas-dev`）

### 2. GAS プロジェクトに紐づけ
Apps Script エディタ → プロジェクトの設定（歯車）→ GCP プロジェクト → 「プロジェクトを変更」→ GCP のプロジェクト番号を入力

**⚠️ 注意:** GCP プロジェクトを変更すると既存のユーザー認証が取り消される。**本番環境には適用しない**こと。開発用プロジェクトにのみ設定する。

### 3. Cloud Logging API の有効化
GCP コンソール → 左上メニュー（≡）→ API とサービス → 「Cloud Logging API」を検索して有効化

### 4. `.clasp.json` に projectId を追加

```json
{
  "scriptId": "...",
  "projectId": "my-project-name-123456",
  "rootDir": "./"
}
```

※ `projectId` には GCP プロジェクトID（文字列: `my-project-name-123456` 等）を指定する。プロジェクト番号（数字のみ）ではないので注意。GCP コンソール → ダッシュボード → プロジェクト情報で確認可能。

## コマンド

```bash
# 最新ログを取得
clasp logs

# リアルタイム監視
clasp logs --watch

# タイムスタンプなしで表示
clasp logs --simplified
```

## 注意事項

| 項目 | 説明 |
|------|------|
| 開発用のみ | 本番（dist）の GCP プロジェクトを変更するとユーザーの再認証が必要になる |
| `console.log` / `console.error` を優先 | `clasp logs` は Cloud Logging 前提。`Logger.log` は実行ログ画面など環境差があるため、CLI で追うログは `console.log` / `console.error` に寄せる |
| ログの遅延 | Cloud Logging への反映には数秒〜十数秒の遅延がある場合がある |
