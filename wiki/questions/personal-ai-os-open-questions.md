---
type: question
status: archived
created: 2026-12-17
updated: 2026-12-17
sources:
  - wiki/sources/personal-ai-os-spec.md
tags:
  - llm-wiki
  - personal-ai-os
  - questions
---

# Personal AI OS βの設計決定と後続課題

2026-12-17にβ版の設計判断を確定した。ここで「解決」とした項目はPC向けβの範囲に対する回答であり、同期・暗号化・本番クラウド連携は後続課題として残る。

## 取得

- **決定:** ChatGPTとClaudeの公式エクスポート相当形式、汎用JSON / JSONL / Markdownを最初に対応する。
- **決定:** 安定経路はユーザーが選択した公式エクスポート／手動ファイルとし、非公式Cookie取得やスクレイピングは行わない。
- **決定:** 同じ原本IDで同じ内容は重複、内容が変われば上書きせず整合性エラーとする。編集履歴は新しいversioned IDで取り込む。

## データモデル

- **決定:** provider、source record ID、conversation IDから安定IDを作り、内容には別のSHA-256を付ける。
- **決定:** message、correction、decision、activityをRaw Event種別とし、派生要約はRaw Event ID配列を必須とする。
- **決定:** JSONLを機械可読の正本、SQLiteを再構築可能な索引、Markdownを人間向け生成ビューとする。

## プライバシー

- **決定:** Raw LogはVault内のGit除外領域`personal-ai-os-data/`に置く。端末暗号化と暗号化バックアップは運用要件とする。
- **決定:** sensitivityはpublic / private / restricted、処理同意はlocal-only / cloud-allowedとする。既定はprivate + local-only。
- **決定:** 取り込み前と直接Storage APIの両方で秘密パターンを拒否する。restrictedは通常Contextから除外する。

## 検索と分析

- **決定:** Obsidian検索は整理済みWiki、SQLite FTS5はRaw / Derived横断検索に使う。ベクトル検索は必要性を評価してから追加する。
- **決定:** Profileはcandidate仮説として根拠数とsource record IDsを保持し、明示指示として扱わない。
- **決定:** βの既定はテスト可能な決定論的要約。Ollamaは任意機能とし、本番採用前に別途評価セットで品質を測る。

## 運用

- **決定:** Context Packは既定12,000文字、検索順位順、機密区分allowlist、原本ID付きとする。
- **決定:** 共通形式はRaw Event、Derived Record、Context PackのJSON Schemaとする。サービス差分はimport adapterへ閉じ込める。
- **決定:** βは監査、冪等再実行、索引再構築、生成ビュー再作成を含む。Raw削除コマンドは設けない。

## 後続フェーズで未確定

- スマホ／クラウド同期の信頼モデル、暗号方式、削除伝播
- 自動アカウント連携に利用できる公式APIと権限範囲
- Ollamaモデル別の要約・抽出品質評価と採用基準
- ユーザーがProfile候補を承認・撤回するUI
- ベクトル検索を追加する定量的な導入基準

## 関連

- [[../entities/personal-ai-os]]
- [[../procedures/personal-ai-os-development-roadmap]]

## 出典

- `raw/sources/personal-ai-os-spec.md`
