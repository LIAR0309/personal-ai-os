---
type: procedure
status: active
created: 2026-12-17
updated: 2026-12-17
sources:
  - wiki/sources/personal-ai-os-spec.md
tags:
  - llm-wiki
  - personal-ai-os
  - development
  - roadmap
---

# Personal AI OS 開発ロードマップ

## 現在地

2026-12-17時点でPC向けβ版は実装・検証済み。Raw Logと派生データを分離し、ChatGPT / Claude / 汎用ファイル取り込みから検索・Context生成まで一貫して動作する。

## フェーズ

| Phase | 目的 | 状態 | 主な完了条件 |
| --- | --- | --- | --- |
| 1 — Raw Log β | 取得可能なAIログを追記型で保存 | completed | 原本ID、取得元、日時、会話ID、重複管理、再試行 |
| 2 — Summary β | 要約・分類・決定・訂正を派生保存 | completed | 原文参照、事実／傾向／推論の分離、失敗時の再処理 |
| 3 — Memory / Search β | 横断検索とContext生成 | completed | 必要情報だけを検索し、根拠原本へ戻れる |
| 4 — Profile / Decision | 嗜好・判断傾向・承認履歴を構造化 | beta-complete | 候補仮説、Decision抽出、重要度判定を実装 |
| 5 — Cross AI | 複数AIで記憶と行動方針を共有 | beta-complete | ChatGPT / Claude入力とprovider-neutral Contextを実装 |
| 6 — Sync | スマホ・ブラウザ・許可済みクラウド連携 | deferred | 信頼・暗号化モデルの選定後に着手 |
| 7 — Autonomous Growth | 収集・選別・整理・改善提案の循環 | deferred | 本番適用と権限変更は承認制 |

## 最初の実装マイルストーン

1. [x] 既存Vaultと取得可能なエクスポート／APIを棚卸しする。
2. [x] Raw Logと派生データのJSON Schemaを確定する。
3. [x] ChatGPT、Claude、汎用形式のローカル取り込みCLIを作る。
4. [x] 安定ID、content hash、ハッシュチェーンによる重複防止・改変検出を実装する。
5. [x] 原本を変更せず、要約とメタデータを別JSONLへ保存する。
6. [x] 原文参照を維持したSQLite FTS5検索とContext生成を実装する。
7. [x] 再実行、部分競合、入力破損、秘密情報、機密区分、Windowsロックをテストする。
8. [x] β版の利用手順、既知の制約、復旧方法、CIを記録する。

## 実装判断

- Python 3.11標準ライブラリ、JSONL、Markdown、SQLite FTS5をβ版の確定構成とする。
- 決定論的なオフライン要約を既定とし、Ollamaは任意のローカルアダプターとする。n8nはβ版必須依存にしない。
- ベクトル検索は初期必須とせず、キーワード検索で不足が確認されてから追加する。
- AIサービスの接続コードを記憶スキーマへ直接組み込まない。
- 機密ログや鍵をGitHubへ送信しない。

## 動作モード

- Discussion Mode: 前提、コスト、保守性、代替案を検討し、合理的なら合意する。
- Execution Mode: 合意済み仕様を実装し、軽微で可逆な判断は自律的に進める。
- HIGH / CRITICAL: 影響、選択肢、AIの推奨、復元方法を示して事前承認を得る。

## 関連

- [[../entities/personal-ai-os]]
- [[../questions/personal-ai-os-open-questions]]
- [[../sources/personal-ai-os-spec]]
- [[../reports/2026-12-17-personal-ai-os-beta-qa]]

## 出典

- `raw/sources/personal-ai-os-spec.md`
