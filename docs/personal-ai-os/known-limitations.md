# Known Limitations

- Automatic ChatGPT / Claude account synchronization is not implemented; beta uses user-selected exports.
- Provider export formats may change and require adapter maintenance.
- The heuristic summarizer is deterministic and offline but intentionally simple.
- Ollama integration is implemented but depends on a separately installed, running model and was not automatically downloaded.
- No reviewed vendor-specific cloud analysis adapter is enabled.
- SQLite FTS5 provides lexical, not semantic-vector, retrieval.
- Profile extraction creates hypotheses; user confirmation UI is not yet implemented.
- Runtime data is not encrypted by the application itself; use OS/full-disk and backup encryption.
- Mobile/cloud sync and deletion propagation are post-β work because they require a selected trust and encryption model.
- Secret scanning is defense in depth, not a proof that content is anonymous.
