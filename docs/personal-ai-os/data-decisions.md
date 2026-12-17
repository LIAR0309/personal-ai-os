# β Data Decisions

This document resolves the open design questions for the PC-only beta.

## Acquisition

- First supported stable path: user-selected official exports or manual files.
- Initial provider adapters: ChatGPT and Claude export structures plus a generic adapter.
- No browser scraping or unofficial session-cookie collection.
- Edited provider messages must arrive with a new versioned source ID. Reusing an ID with changed content is rejected and the original remains intact.

## IDs and deduplication

- Raw ID: SHA-256-derived ID over provider/source record/conversation identity.
- Content receives its own SHA-256 hash.
- Identical retry: counted as duplicate.
- Same stable ID with different content: integrity error, never overwrite.
- Raw and derived JSONL files use a separate chained record hash to detect manual alteration.
- Export-file checksums and the Raw Event IDs produced from each file are stored in a separate append-only Import Manifest, so a later full export can add messages without changing existing events.

## Markdown and JSON

- JSONL: canonical event and derived record data.
- SQLite: rebuildable search index.
- Markdown: documentation, generated profile, and Context Pack views.
- Imported source files: read-only and kept outside Git-managed runtime output.

## Privacy boundary

- Runtime data remains under ignored `personal-ai-os-data/`.
- `public`, `private`, and `restricted` are the canonical sensitivity levels.
- `local-only` is the default processing consent.
- Secrets are refused before ingestion; personal-data warnings remain visible to audits.

## Search

- SQLite FTS5 is the beta retrieval engine because it is deterministic, local, rebuildable, and included in Python's SQLite build on the target machine.
- Obsidian search remains for curated Wiki reading.
- Vector retrieval is deferred until an evaluation demonstrates a recall problem that FTS5 cannot meet.

## Profile

- Extracted preferences and decision patterns remain `candidate` hypotheses.
- Evidence count and source derived-record IDs are retained.
- New explicit user instructions always override profile candidates.

## Claims and decisions

- A Derived Record keeps its summary lists for straightforward consumption and also stores canonical structured claims.
- Every claim includes category, explicit/inferred provenance, Raw Event IDs, confidence, and state.
- Decisions use `confirmed`, `proposed`, `rejected`, or `withdrawn`; non-decision claims use `current`.
- User-authored exact text is explicit evidence. Provider output without an exact user source match is retained as lower-confidence inference, never silently promoted to fact.

## Context Packs

- Default maximum: 12,000 characters.
- Default allowed sensitivity: `public` and `private`.
- `restricted` requires explicit command selection and is never cloud-authorized automatically.
- Provider adapters receive the same neutral schema; provider-specific prompting remains outside memory storage.

## Recovery scope

- β includes integrity audit, idempotent replay, rebuildable index, and atomic generated views.
- The system exposes no delete command in β, avoiding accidental Raw Log deletion.
- Encrypted backup and cross-device deletion orchestration remain post-β deployment work.
