# Personal AI OS

**English** | [日本語](README.ja.md)

Personal AI OS is a local-first, model-independent memory layer for an Obsidian Vault. It imports AI conversation exports without modifying the source, preserves an auditable raw log, derives searchable memories, and produces bounded context packs for different AI tools.

This public repository contains only source code, documentation, schemas, tests, and fictional sample data. Real conversation logs and generated runtime data are intentionally excluded.

## Why it exists

AI services keep memory in separate silos. Personal AI OS gives the user ownership of the shared memory layer while keeping model providers replaceable.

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

## How thinking-stage data gets in

Day to day, ideas are still in their thinking stage: brainstorming sessions with ChatGPT and notes captured through a custom Discord bot named **Obsidian chat**. The bot transfers both the raw data and a summary to the PC, where they land in the Vault's `Sources/` folder.

Each transferred note contains the date, content, summary, memo, and open questions to check next, with the original memo folded at the end. Summarization is currently handled by Qwen3.5 9B; the plan is to optimize the prompt and move to an even lighter model.

## Implemented in the beta

- ChatGPT mapping, Claude chat messages, generic JSON, JSONL, Markdown, and text importers
- Append-only JSONL logs protected by SHA-256 hash chains
- Stable IDs, duplicate detection, conflict rejection, and import manifests
- Deterministic offline summaries and an optional local Ollama adapter
- Structured claims with provenance, confidence, source event IDs, and decision state
- SQLite FTS5 retrieval and sensitivity-aware context packs
- Transparent profile candidates that never override explicit user instructions
- Secret detection, local/cloud consent checks, integrity audit, and risk classification
- Python CLI, JSON Schemas, automated tests, and GitHub Actions

## Quick start

Requires Python 3.11 or later.

```bash
python -m pip install -e .
python -m personal_ai_os --vault demo-vault init
python -m personal_ai_os --vault demo-vault pipeline examples/personal-ai-os/sample-export.json
python -m personal_ai_os --vault demo-vault search "local-first"
python -m personal_ai_os --vault demo-vault context "local-first project" --provider gpt
python -m personal_ai_os --vault demo-vault audit
```

Runtime records are written below `personal-ai-os-data/`, which is ignored by Git. Do not commit a real runtime directory.

## Safety model

- Source exports are read-only inputs.
- Raw events are immutable; corrections become new events.
- Derived records always retain references to their source events.
- `local-only` is the default consent level.
- Restricted records are not authorized for cloud processing.
- Known secret formats are rejected before ingestion and before persistence.

See [Security](SECURITY.md), [architecture](docs/personal-ai-os/architecture.md), and [privacy design](docs/personal-ai-os/privacy-and-security.md).

## Project status

The PC-only beta is implemented and tested. Automatic account synchronization, mobile/cloud synchronization, encrypted backup orchestration, vendor-specific cloud adapters, a profile approval UI, vector retrieval, and autonomous production self-modification remain future work. See [ROADMAP.md](ROADMAP.md) and [SPEC.md](SPEC.md).

## Tests

```bash
python -m compileall -q personal_ai_os scripts/personal-ai-os.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The current suite contains 26 tests covering provenance, immutability, idempotence, concurrency, tamper detection, privacy controls, retrieval, context generation, CLI behavior, documentation links, and schemas.

## License

MIT. See [LICENSE](LICENSE).
