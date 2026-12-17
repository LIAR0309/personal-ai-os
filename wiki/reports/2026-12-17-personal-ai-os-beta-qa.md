---
type: report
status: active
created: 2026-12-17
updated: 2026-12-17
sources:
  - ../sources/personal-ai-os-spec.md
  - ../../docs/personal-ai-os/README.md
tags:
  - llm-wiki
  - personal-ai-os
  - qa
  - beta
---

# Personal AI OS β QA 2026-12-17

## 結論

原仕様のPC向けβ版完了条件を満たした。Raw Log、派生要約、検索・Context、Profile候補、重要度判定、複数AI入力アダプター、秘密情報防止、監査、CIを実装し、外部依存なしのテストと実CLIスモークテストに成功した。

## 実装範囲

- ChatGPT `mapping`形式、Claude `chat_messages`形式、汎用JSON / JSONL / Markdown取り込み
- 読み取り専用インポートとsource SHA-256
- 安定ID、content SHA-256、追記型JSONL、レコードハッシュチェーン
- 同一入力の冪等処理と同一ID内容差し替え拒否
- 決定論的オフライン要約、任意のローカルOllamaアダプター
- Raw Event ID付き派生要約、構造化claim、Decision / Correction / Preference抽出
- claimごとの明示／推論、confidence、根拠イベント、Decision状態管理
- SQLite FTS5検索、機密区分allowlist、文字数上限付きContext Pack
- Profile候補、LOW / MEDIUM / HIGH / CRITICAL重要度判定
- 秘密パターン拒否、クラウド送信同意、restricted除外、整合性監査
- JSON Schema、運用・復旧・制約文書、GitHub Actions

## 自動検証

```text
ruff check personal_ai_os tests scripts/personal-ai-os.py
All checks passed!

python -m compileall -q personal_ai_os scripts/personal-ai-os.py
success

python -m unittest discover -s tests -p "test_*.py" -v
26 tests passed
```

テストは原文保持、Import Manifest、後日の全量再エクスポート、重複防止、同一ID競合時の部分書き込み防止、並行writer、分析失敗時のRaw保護、改変検出、秘密拒否、ChatGPT / Claude形式、自動判定、イベント種別、claim provenance、Decision状態、検索、restricted除外、Context上限、Profile仮説、重要度制度、クラウド同意、冪等パイプライン、CLI、文書リンク、JSON Schemaを対象とする。

## 実CLIスモークテスト

ダミー入力を一時Vaultで処理した。

- 初回: Raw 3件追加、Import Manifest 1件追加、Derived 1件追加、4文書索引、監査エラー0
- 2回目: Raw追加0／重複3、Import Manifest追加0／重複1、Derived追加0、索引4文書、同じhash chain head、監査エラー0
- `search "local-first"`: RawとDerivedをsource IDs付きで取得
- `context "local-first project" --provider gpt --max-chars 1000`: JSON / Markdownを生成
- `assess --data-loss`: CRITICAL、事前承認必須、停止・復旧計画を推奨

## ビルド

`uv build --offline`でsdistとwheelの生成に成功。license metadataの警告を修正済み。生成wheelを別のPython 3.11仮想環境へオフラインインストールし、インストール済みパッケージから`init`、`pipeline`、`audit`が成功した。

## 原仕様完了条件との対応

| 条件 | 証拠 |
| --- | --- |
| ログ原本を保存 | 読み取り専用import、Raw Event JSONL、source hash |
| 原本不変・重複管理 | 安定ID、content hash、append-only chain、conflict reject |
| 要約を別レコード保存 | Derived Record JSONL |
| 要約から原本へ戻れる | 必須`raw_event_ids`、claim別source IDs、provenance audit |
| 記憶検索・Context生成 | SQLite FTS5とContext Pack |
| 失敗時に原本を失わず再試行 | Raw／Derived分離、冪等処理、部分書き込み防止 |
| モデル・検索方式を交換可能 | AnalysisProvider、import adapter、SearchIndexの分離 |
| テスト・利用手順・制約 | 26 tests、docs、CI、release record |

## 後続フェーズ

自動アカウント同期、スマホ／クラウド同期、暗号化バックアップ、クラウドベンダー固有アダプター、Profile承認UI、ベクトル検索はβの完了条件外であり、信頼モデル・公式API・評価基準の確定後に実装する。

## 関連

- [[../entities/personal-ai-os]]
- [[../procedures/personal-ai-os-development-roadmap]]
- [[../questions/personal-ai-os-open-questions]]

## 出典

- `raw/sources/personal-ai-os-spec.md`
- `docs/personal-ai-os/`
- `tests/test_personal_ai_os.py`
