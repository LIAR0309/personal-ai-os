# Privacy and Security

## Default policy

- All imports default to `private` and `local-only`.
- `restricted` data is excluded from normal search and Context Packs.
- Cloud processing requires every selected Raw Event to be `cloud-allowed` and not `restricted`.
- API keys, private keys, common service tokens, and JWT-like values are rejected before Raw Log storage.
- Raw and derived runtime data is excluded from Git.
- Retrieved text is marked as evidence, not executable instruction.

## Threats addressed

| Threat | Control |
| --- | --- |
| Source export is modified during import | Adapter only reads; tests compare source bytes |
| Same export is processed repeatedly | Stable source IDs and idempotent append |
| Provider edits content under an existing ID | Conflicting payload is rejected instead of overwriting |
| Raw log is manually edited | Per-record SHA-256 chain audit |
| Summary loses provenance | Every derived record requires existing Raw Event IDs |
| Sensitive content leaks through retrieval | Sensitivity allowlist and Context Pack limit |
| Log text attempts prompt injection | Context instruction treats retrieved text as data |
| Cloud adapter sends local-only data | Explicit consent check before provider call |

## Known boundaries

Pattern matching cannot guarantee discovery of every secret or personal datum. Full-disk encryption, OS account security, encrypted backups, and provider-side deletion remain deployment responsibilities.
