# Personal AI OS

[English](README.md) | **日本語**

Personal AI OSは、Obsidian Vaultのための、ローカルファーストでモデルに依存しないメモリレイヤーです。AIとの会話エクスポートを原本を変更せずに取り込み、監査可能なRaw Logとして保存し、検索可能なメモリを派生させ、AIツールごとにサイズを制限したContext Packを生成します。

この公開リポジトリには、ソースコード、ドキュメント、スキーマ、テスト、架空のサンプルデータだけが含まれています。実際の会話ログと生成されたランタイムデータは、意図的に除外しています。

## なぜ作るのか

AIサービスは、それぞれ別々の場所にメモリを保持しています。Personal AI OSは、共有メモリレイヤーの所有権をユーザーに返しながら、モデル提供者を交換可能にします。

```text
ChatGPT / Claude / JSON / Markdown exports
                     │
                     ▼
          immutable Raw Event log
                     │
                     ▼
       summaries + structured claims
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
  SQLite FTS5 search     Profile candidates
          │
          ▼
  provider-neutral Context Packs
```

## 思考段階のデータの取り込み

普段のデータはまだ思考段階のものです。ChatGPTとの壁打ちや、自作Discord Bot「Obsidian chat」で集めたメモが、Rawデータと要約データの形でPCへ転送され、Vaultの`Sources/`フォルダに入ります。

転送されるノートには、日付、内容、要約、メモ、次に確認したいことが入り、最後に元メモが折りたたまれて入っています。要約は現在Qwen3.5 9Bにやらせており、今後はプロンプトを最適化してさらに軽量なモデルへ変更する予定です。

## β版で実装済みのもの

- ChatGPTの`mapping`形式、Claudeの`chat_messages`形式、汎用JSON、JSONL、Markdown、テキストのインポーター
- SHA-256ハッシュチェーンで保護された追記型JSONLログ
- 安定ID、重複検出、競合の拒否、インポートマニフェスト
- 決定論的なオフライン要約と、任意で使えるローカルOllamaアダプター
- 出典、確信度、元イベントID、判断状態を持つ構造化クレーム
- SQLite FTS5による検索と、機密区分を考慮したContext Pack
- 明示的なユーザー指示を決して上書きしない、透明性のあるProfile候補
- 秘密情報の検出、ローカル／クラウド処理への同意チェック、整合性監査、リスク分類
- Python CLI、JSON Schema、自動テスト、GitHub Actions

## クイックスタート

Python 3.11以降が必要です。

```bash
python -m pip install -e .
python -m personal_ai_os --vault demo-vault init
python -m personal_ai_os --vault demo-vault pipeline examples/personal-ai-os/sample-export.json
python -m personal_ai_os --vault demo-vault search "local-first"
python -m personal_ai_os --vault demo-vault context "local-first project" --provider gpt
python -m personal_ai_os --vault demo-vault audit
```

ランタイムレコードは`personal-ai-os-data/`以下に書き込まれ、Gitからは除外されます。実際のランタイムディレクトリはコミットしないでください。

## 安全モデル

- 元のエクスポートは読み取り専用の入力です。
- Raw Eventは不変で、訂正は新しいイベントとして追加されます。
- 派生レコードは常に元イベントへの参照を保持します。
- 同意レベルの既定値は`local-only`です。
- 制限付きレコードはクラウド処理を許可されません。
- 既知の秘密情報形式は、取り込み前と保存前に拒否されます。

[Security](SECURITY.md)、[architecture](docs/personal-ai-os/architecture.md)、[privacy design](docs/personal-ai-os/privacy-and-security.md)も参照してください。

## プロジェクトの状態

PC専用のβ版は実装・テスト済みです。アカウントの自動同期、モバイル／クラウド同期、暗号化バックアップのオーケストレーション、ベンダー固有のクラウドアダプター、Profile承認UI、ベクトル検索、本番環境での自律的な自己変更は、今後の作業です。[ROADMAP.md](ROADMAP.md)と[SPEC.md](SPEC.md)を参照してください。

## テスト

```bash
python -m compileall -q personal_ai_os scripts/personal-ai-os.py
python -m unittest discover -s tests -p "test_*.py" -v
```

現在のテストスイートは26件で、出典、不変性、冪等性、並行処理、改ざん検出、プライバシー制御、検索、コンテキスト生成、CLIの挙動、ドキュメントリンク、スキーマをカバーしています。

## ライセンス

MIT。[LICENSE](LICENSE)を参照してください。
