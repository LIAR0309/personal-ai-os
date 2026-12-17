# Security and privacy

## Public repository boundary

This repository is designed to contain only software, documentation, schemas, tests, and fictional examples. It must not contain:

- real AI exports, conversation histories, profile data, or generated memories;
- API keys, access tokens, passwords, cookies, private keys, or environment files;
- personal contact, health, financial, legal, location, or identity data;
- a generated `personal-ai-os-data/` runtime directory.

The runtime directory and common secret files are excluded by `.gitignore`. Before publishing a contribution, inspect both the working tree and Git history because deleting a secret in a later commit does not remove it from history.

## Runtime controls

- Imports never modify their source file.
- Raw and derived logs use append-only chained records.
- Known secret formats are rejected at importer and storage boundaries.
- Cloud analysis requires both configuration permission and per-event `cloud-allowed` consent.
- `restricted` events cannot be sent to a cloud provider.
- The audit command validates integrity, provenance, secret patterns, and index state.

## Reporting a vulnerability

Do not open a public issue containing a secret or personal data. Use GitHub's private vulnerability reporting feature when enabled, or contact the repository owner through a private channel shown on their GitHub profile.
