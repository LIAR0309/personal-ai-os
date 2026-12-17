# Operations and Recovery

## Routine

1. Place a provider export in a local private folder.
2. Run `pipeline` with the selected file.
3. Run `search` or generate a `context` pack.
4. Run `audit` before and after configuration changes.

## Retry behavior

`pipeline` is idempotent. Reprocessing the same export reports duplicates and does not create duplicate summaries. A failed analysis leaves the Raw Log intact; rerun `summarize`, then `index`, `profile`, and `audit`.

## Recovery

- Index damage: delete only the SQLite index after making a backup, then run `index`.
- Generated profile/context damage: run `profile` or `context` again.
- Raw or derived integrity failure: stop processing. Restore the affected runtime data from a trusted local backup; do not rewrite hashes to hide the failure.
- Stale lock after an abnormal process exit: confirm no writer is running before removing `.writer.lock`.

## Backup

Back up the entire `personal-ai-os-data/` directory using an encrypted local backup system. The CLI deliberately does not upload, email, or synchronize backups.

## Upgrade

Schema versions are explicit in every record. A future migration must write a new derived record or a new data root; it must not mutate Raw Event history in place.
