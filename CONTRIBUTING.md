# 開発とリリースの手順

clasp-skill の変更・リリースの進め方です。使い方は [README](README.md) を見てください。

## このリポジトリの成り立ち

このリポジトリは、作者が日常で使っているスキル（正本）から、公開してよいファイルだけを書き出した**配布用のコピー**です。更新は正本から配布用へ一方向に流れます。配布用を直接直しても、次の同期で正本の内容に上書きされます。

そのため、外からの提案は次のように扱います。

- **Issue は歓迎です。** 誤り・分かりにくい箇所・動かなかった手順を教えてください。再現できる環境（OS、clasp のバージョン、実行したコマンド）があると助かります。
- **Pull Request も見ますが、そのままマージはしません。** 内容を正本へ取り込んでから、同期で配布用へ反映します。取り込む際は、提案してくださった方を Release のノートに書きます。
- 誤字・リンク切れの修正のような小さな変更は、Issue に一行書くだけで十分です。

## 作者向け：変更の進め方

`main` へは直接 push せず、ブランチを切って Pull Request で入れます。

1. 正本のスキルを直し、テストを通す（正本側で `python -m pytest`）
2. 正本から同期する（`scripts/sync-dist.sh` は既定で確認だけ、`--apply` で書き出す）
3. 書き出した差分に、個人のパス・メール・scriptId・認証情報が無いか確認する
4. ブランチを切ってコミットし、Pull Request を作る
5. マージは squash に統一する。マージしたブランチは自動で削除される

同期の対象は `scripts/dist-files.txt` に書いたファイルだけです。`README.md`・`SKILL.en.md`・`LICENSE`・`docs/` は配布用で直接管理します。`SKILL.md` を変えたときは、同じ Pull Request で `SKILL.en.md`（英訳）も更新します。

## バージョン

バージョンはタグと GitHub Release で管理します。ファイルには書きません。

| 変更の内容 | 上げる桁 | 例 |
| --- | --- | --- |
| 文書の修正・誤記の訂正 | 3桁目 | 0.2.0 → 0.2.1 |
| 手順やスクリプトの追加・変更 | 2桁目 | 0.2.1 → 0.3.0 |

1.0.0 になるまでは、2桁目を上げる変更で手順が変わることがあります。変わる場合は Release のノートに書きます。

## リリース手順

1. 上の手順で変更を main にマージする
2. main を最新にして、タグと GitHub Release を作る

```bash
git switch main && git pull --ff-only
gh release create v0.x.y --target main --title "v0.x.y" --notes-file <ノートのファイル>
```

---

## English summary

This repository is a published copy of the skill the author uses day to day, synced one way from a private source. Edits made here directly are overwritten by the next sync.

- **Issues are welcome** — please include your OS, clasp version, and the command you ran.
- **Pull requests are reviewed but not merged as-is.** The change is ported into the source and reaches this repo through the next sync; contributors are credited in the release notes.
- Versions are tracked with git tags and GitHub Releases (`v0.x.y`); there is no version file.
