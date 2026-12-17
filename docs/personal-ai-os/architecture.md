# Architecture

```text
Provider export (read-only)
        │
        ▼
Import adapter ── secret rejection
        │
        ├── Import Manifest (source checksum + event IDs)
        ▼
Raw Event JSONL ── SHA-256 append-only chain
        │
        ├── AnalysisProvider (heuristic / Ollama / reviewed adapter)
        ▼
Derived Record JSONL ── claims + raw_event_ids provenance
        │
        ├── Profile candidates
        └── SQLite FTS5 index
                    │
                    ▼
            Context Pack (JSON / Markdown)
```

## Separation boundaries

- `importers.py`: provider-specific export formats only
- `models.py`: vendor-neutral canonical schema
- `storage.py`: append-only persistence and integrity
- `summary.py`: replaceable analysis interface
- `search.py`: replaceable retrieval implementation
- `context.py`: provider-neutral context output
- `security.py`: secret detection and egress policy
- `policy.py`: action-risk classification

Changing a model, importer, or search implementation does not rewrite Raw Events.

## Data location

`config/personal-ai-os.toml` controls the local data root. The default `personal-ai-os-data/` is ignored by Git and contains:

```text
raw/events.jsonl
imports/manifests.jsonl
derived/records.jsonl
profile/profile.json
profile/profile.md
index/personal-ai-os.sqlite3
contexts/*.json
contexts/*.md
manifest.json
```

JSONL is the machine-readable source of truth. Markdown is a generated human-readable view, not a replacement for provenance records.

Each derived claim records its category, explicit/inferred provenance, source Raw Event IDs, confidence, and state. Decision claims distinguish `confirmed`, `proposed`, `rejected`, and `withdrawn`; this prevents a suggestion or a later withdrawal from being flattened into a confirmed decision.
