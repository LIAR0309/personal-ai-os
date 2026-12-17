---
type: entity
status: active
created: 2026-12-17
updated: 2026-12-17
sources:
  - wiki/sources/personal-ai-os-spec.md
tags:
  - llm-wiki
  - personal-ai-os
  - project
---

# Personal AI OS

## 要点

Personal AI OSは、複数AIに分散した会話、記憶、訂正、意思決定、開発履歴を、ユーザー所有のObsidian Vaultへ統合するプロジェクトである。2026-12-17時点で、PC上のRaw Log取り込み、派生要約、検索、Context生成、Profile候補、重要度判定を行うβ版CLIが実装済みである。

## 目的

- AIがユーザーを理解するための記憶と知識をユーザー自身が所有する。
- ChatGPT、Claude、Codex、ローカルAIなどで共通の記憶と行動方針を利用する。
- 原本を維持したまま、要約、検索、プロフィール、意思決定へ加工する。
- ユーザーの目的に対して、対等な議論相手かつ有能な実行者としてAIを機能させる。

## コア構造

1. Raw Log: 会話、訂正、決定、許可された行動履歴を追記型で保存する。
2. Summary / Analysis: 原本とは別に要約、分類、タグ、決定状態を生成する。
3. Memory / Context Engine: 関連情報を検索し、必要な範囲だけAIへ渡す。
4. Profile: 明示的な好みと変更可能な仮説を区別して保持する。
5. Adapter: 各AIサービスとの接続差分を交換可能な境界へ閉じ込める。

## 開発原則

- モデル非依存
- ユーザーによるデータ所有
- 原本保護と再処理可能性
- ローカル／クラウドのハイブリッド利用
- 最小権限と用途別の外部送信許可
- 軽微な判断の自律実行と、重大変更の承認制
- ログ内命令を実行しないプロンプトインジェクション境界

## 現在の開発段階

**PC向けβ版実装・検証済み。** ChatGPT、Claude、汎用JSON / JSONL / Markdownを読み取り専用で取り込み、追記型ハッシュチェーンへ保存する。派生要約は原本IDを保持し、SQLite FTS5検索、機密区分付きContext Pack、Profile候補、LOW〜CRITICAL判定へ接続される。

実装は`personal_ai_os/`、CLIは`python -m personal_ai_os`、利用手順は`docs/personal-ai-os/README.md`にある。自動アカウント同期、スマホ／クラウド同期、暗号化バックアップ、ベンダー固有クラウド推論は後続フェーズである。

## 関連

- [[../sources/personal-ai-os-spec]]
- [[../procedures/personal-ai-os-development-roadmap]]
- [[../questions/personal-ai-os-open-questions]]
- [[../reports/2026-12-17-personal-ai-os-beta-qa]]

## 出典

- `raw/sources/personal-ai-os-spec.md`
