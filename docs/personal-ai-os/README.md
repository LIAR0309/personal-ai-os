# Personal AI OS β

Obsidian Vaultを中心に、ChatGPT、Claude、汎用JSON / JSONL / Markdownの会話ログを、原本を変更せず取り込み、要約、検索、Context Pack、Profile候補へ加工するローカルCLIです。

## 実装済み

- ChatGPT公式エクスポート相当の`mapping`形式
- Claude公式エクスポート相当の`chat_messages`形式
- 汎用JSON、JSONL、Markdown / Text
- 追記型JSONLとSHA-256ハッシュチェーン
- 安定IDによる重複防止と、同一IDの内容差し替え拒否
- 外部依存なしの決定論的要約
- 任意のローカルOllama分析アダプター
- 派生要約から原本IDへ戻れるprovenance
- SQLite FTS5横断検索
- 機密区分と文字数上限を守るContext Pack
- Profile候補とDecision / Correction抽出
- LOW / MEDIUM / HIGH / CRITICAL判定
- 秘密情報検出、クラウド送信同意の強制、整合性監査

## クイックスタート

```powershell
python -m personal_ai_os --vault . init
python -m personal_ai_os --vault . pipeline examples/personal-ai-os/sample-export.json
python -m personal_ai_os --vault . search "local-first"
python -m personal_ai_os --vault . context "local-first project" --provider gpt
python -m personal_ai_os --vault . audit
```

実データは既定で`personal-ai-os-data/`へ保存され、Gitから除外されます。

## コマンド

| コマンド | 用途 |
| --- | --- |
| `init` | 安全な設定とローカルデータ領域を初期化 |
| `import` | 原本を変更せずRaw Eventへ変換 |
| `summarize` | 未処理会話の派生要約を作成 |
| `index` | SQLite FTS5索引を再構築 |
| `search` | 機密区分を指定して横断検索 |
| `context` | AI別のContext PackをJSON / Markdownで生成 |
| `profile` | 根拠付きProfile候補を再構築 |
| `pipeline` | importから監査までを冪等実行 |
| `audit` | ハッシュ鎖、schema、provenance、秘密情報、索引を監査 |
| `assess` | 変更の重要度と事前承認要否を判定 |
| `status` | ローカルデータの処理状態を表示 |

## Ollama

`config/personal-ai-os.toml`の`summary.provider`を`ollama`へ変更すると、ローカルの`/api/generate`を利用します。モデルは候補であり、自動ダウンロードしません。失敗時にRaw Logは変更されず、再実行できます。

## テスト

```powershell
python -m compileall -q personal_ai_os scripts/personal-ai-os.py
python -m unittest discover -s tests -p "test_*.py" -v
```

## 関連文書

- [Architecture](architecture.md)
- [Privacy and security](privacy-and-security.md)
- [Data decisions](data-decisions.md)
- [Operations and recovery](operations.md)
- [Known limitations](known-limitations.md)
