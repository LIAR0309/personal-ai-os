"""Operational audit covering integrity, provenance, secrets, and generated state."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import Any

from .security import scan_text
from .storage import DataStore


def audit_store(store: DataStore) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    try:
        integrity = store.verify()
    except (
        Exception
    ) as exc:  # audit must report domain and malformed-file errors uniformly
        integrity = None
        errors.append({"kind": "integrity", "message": str(exc)})
    if integrity is not None:
        for event in store.iter_raw():
            for finding in scan_text(event.content):
                target = errors if finding.severity == "error" else warnings
                target.append(
                    {"kind": finding.kind, "message": f"{event.id}: {finding.message}"}
                )
        raw_ids = {event.id for event in store.iter_raw()}
        for record in store.iter_derived():
            if not set(record.raw_event_ids).issubset(raw_ids):
                errors.append(
                    {
                        "kind": "provenance",
                        "message": f"{record.id} has missing raw sources",
                    }
                )
            for finding in scan_text(record.summary):
                target = errors if finding.severity == "error" else warnings
                target.append(
                    {"kind": finding.kind, "message": f"{record.id}: {finding.message}"}
                )
    index_status: dict[str, Any] = {"exists": store.index_path.exists(), "documents": 0}
    if store.index_path.exists():
        try:
            with closing(sqlite3.connect(store.index_path)) as connection:
                index_status["documents"] = connection.execute(
                    "SELECT COUNT(*) FROM documents"
                ).fetchone()[0]
        except sqlite3.Error as exc:
            errors.append({"kind": "index", "message": str(exc)})
    return {
        "ok": not errors,
        "integrity": integrity,
        "index": index_status,
        "errors": errors,
        "warnings": warnings,
    }
