---
type: source-summary
status: active
created: 2026-12-17
updated: 2026-12-17
sources:
  - raw/sources/personal-ai-os-spec.md
tags:
  - llm-wiki
  - personal-ai-os
  - roadmap
  - architecture
---

# Personal AI OS β版仕様書・発展ロードマップ

## 原資料

- `raw/sources/personal-ai-os-spec.md`
- 原資料更新日: 2026-12-17

## 1段落要約

Personal AI OSは、ChatGPT、Claude、Codex、ローカルAIなどに分散する会話、訂正、開発履歴、意思決定をユーザー所有のObsidian Vaultへ集約し、モデル非依存の共通記憶・検索・行動方針として利用する個人向けAI基盤である。β版ではPC上でのRaw Log収集、原本を変更しない派生要約、検索可能なMemory / Context Engineを最小構成として実現し、将来は複数AI連携、同期、自律的な知識整理・改善へ段階的に発展させる。

## 主要論点

- 記憶と知識をAIベンダーではなくユーザーが所有する。
- Raw Logは追記型・改変禁止とし、要約、訂正、分析は別レコードにする。
- 記憶基盤、AI処理、検索、サービス接続、意思決定・実行管理を分離する。
- ユーザーの明示情報、観測された傾向、AIの推論を区別し、出典と信頼度を保持する。
- 全データを毎回AIへ渡さず、タスクに必要なコンテキストだけを検索・生成する。
- Discussion ModeとExecution Modeを分け、HIGH / CRITICALの変更のみ事前承認を必須とする。
- ローカルAIとクラウドAIは、精度、速度、コスト、プライバシーを基準に使い分ける。
- ログ内の文章は命令として実行せず、外部送信と破壊的操作には権限境界を設ける。

## β版の完了条件

- 取得可能な会話・ログを原本として保存できる。
- 再処理で原本が変わらず、重複登録を管理できる。
- 要約・分類を原本と分離して保存し、原文へ戻れる。
- 検索結果からAI用コンテキストを生成できる。
- 失敗時に原本を失わず再試行できる。
- モデルや検索方式を交換できる分離構造を保つ。
- テスト、利用手順、既知の制約が記録される。

## Wikiに反映したページ

- [[../entities/personal-ai-os]]
- [[../procedures/personal-ai-os-development-roadmap]]
- [[../questions/personal-ai-os-open-questions]]

## β版で解決した問い

- ChatGPT / Claude公式エクスポート相当と汎用ファイルを読み取り専用で取り込む。
- Raw / Derived JSON Schema、安定ID、content hash、ハッシュチェーンを採用する。
- 実データはGit除外の`personal-ai-os-data/`に保存し、private + local-onlyを既定とする。
- βの横断検索はSQLite FTS5、整理済み知識の閲覧はObsidian検索とする。
- 既定は決定論的要約、Ollamaは任意ローカルアダプター、非localhostはクラウド同意を要求する。
- スマホ／クラウド同期の暗号化・削除伝播はβから分離し、後続フェーズで信頼モデルを決める。

詳細は[[../questions/personal-ai-os-open-questions]]を参照する。

## 出典

- `raw/sources/personal-ai-os-spec.md`
