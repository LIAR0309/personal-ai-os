"""Append-only local storage with hash-chain verification and idempotency."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import IntegrityError
from .models import DerivedRecord, RawEvent
from .security import reject_secrets
from .utils import (
    atomic_write_text,
    canonical_json,
    file_lock,
    read_jsonl,
    sha256_text,
    stable_id,
    utc_now,
)


@dataclass(frozen=True, slots=True)
class AppendResult:
    added: int
    duplicates: int
    ids: tuple[str, ...]


class DataStore:
    """Owns only generated Personal AI OS data; source imports remain read-only."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.raw_path = self.root / "raw" / "events.jsonl"
        self.import_manifest_path = self.root / "imports" / "manifests.jsonl"
        self.derived_path = self.root / "derived" / "records.jsonl"
        self.profile_json_path = self.root / "profile" / "profile.json"
        self.profile_markdown_path = self.root / "profile" / "profile.md"
        self.index_path = self.root / "index" / "personal-ai-os.sqlite3"
        self.context_dir = self.root / "contexts"
        self.manifest_path = self.root / "manifest.json"
        self.lock_path = self.root / ".writer.lock"

    def initialize(self) -> None:
        for directory in (
            self.raw_path.parent,
            self.import_manifest_path.parent,
            self.derived_path.parent,
            self.profile_json_path.parent,
            self.index_path.parent,
            self.context_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        if not self.raw_path.exists():
            self.raw_path.touch()
        if not self.derived_path.exists():
            self.derived_path.touch()
        if not self.import_manifest_path.exists():
            self.import_manifest_path.touch()
        if not self.manifest_path.exists():
            self._write_manifest()

    def _write_manifest(self) -> None:
        raw_count = (
            sum(1 for _ in read_jsonl(self.raw_path)) if self.raw_path.exists() else 0
        )
        derived_count = (
            sum(1 for _ in read_jsonl(self.derived_path))
            if self.derived_path.exists()
            else 0
        )
        import_count = (
            sum(1 for _ in read_jsonl(self.import_manifest_path))
            if self.import_manifest_path.exists()
            else 0
        )
        value = {
            "schema_version": "1.0",
            "updated_at": utc_now(),
            "raw_event_count": raw_count,
            "derived_record_count": derived_count,
            "import_manifest_count": import_count,
            "raw_log": str(self.raw_path.relative_to(self.root)).replace("\\", "/"),
            "derived_log": str(self.derived_path.relative_to(self.root)).replace(
                "\\", "/"
            ),
        }
        atomic_write_text(
            self.manifest_path, json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )

    @staticmethod
    def _envelope(payload: dict[str, Any], previous_hash: str) -> dict[str, Any]:
        record_hash = sha256_text(
            canonical_json({"payload": payload, "previous_hash": previous_hash})
        )
        return {
            "payload": payload,
            "previous_hash": previous_hash,
            "record_hash": record_hash,
        }

    @staticmethod
    def _verify_envelopes(path: Path) -> tuple[int, str]:
        previous_hash = "GENESIS"
        count = 0
        for line_number, envelope in enumerate(read_jsonl(path), 1):
            if set(envelope) != {"payload", "previous_hash", "record_hash"}:
                raise IntegrityError(
                    f"Unexpected envelope keys at {path}:{line_number}"
                )
            if envelope["previous_hash"] != previous_hash:
                raise IntegrityError(f"Hash chain break at {path}:{line_number}")
            expected = sha256_text(
                canonical_json(
                    {"payload": envelope["payload"], "previous_hash": previous_hash}
                )
            )
            if envelope["record_hash"] != expected:
                raise IntegrityError(f"Record hash mismatch at {path}:{line_number}")
            previous_hash = expected
            count += 1
        return count, previous_hash

    def verify(self) -> dict[str, Any]:
        self.initialize()
        raw_count, raw_head = self._verify_envelopes(self.raw_path)
        import_count, import_head = self._verify_envelopes(self.import_manifest_path)
        derived_count, derived_head = self._verify_envelopes(self.derived_path)
        for event in self.iter_raw():
            event.validate()
        raw_ids = {event.id for event in self.iter_raw()}
        for envelope in read_jsonl(self.import_manifest_path):
            payload = envelope["payload"]
            required = {
                "schema_version",
                "id",
                "source_sha256",
                "source_file_name",
                "provider",
                "captured_at",
                "raw_event_ids",
            }
            if set(payload) != required:
                raise IntegrityError(
                    f"Invalid import manifest fields: {payload.get('id', 'unknown')}"
                )
            if len(payload["source_sha256"]) != 64:
                raise IntegrityError(f"Invalid source checksum: {payload['id']}")
            missing = set(payload["raw_event_ids"]) - raw_ids
            if missing:
                raise IntegrityError(
                    f"Import manifest {payload['id']} references missing raw events: {missing}"
                )
        for record in self.iter_derived():
            record.validate()
            missing = set(record.raw_event_ids) - raw_ids
            if missing:
                raise IntegrityError(
                    f"Derived record {record.id} references missing raw events: {missing}"
                )
        return {
            "raw_count": raw_count,
            "raw_head": raw_head,
            "import_count": import_count,
            "import_head": import_head,
            "derived_count": derived_count,
            "derived_head": derived_head,
        }

    @staticmethod
    def _payloads_by_id(path: Path) -> dict[str, dict[str, Any]]:
        return {
            str(item["payload"]["id"]): item["payload"] for item in read_jsonl(path)
        }

    @staticmethod
    def _equivalent_payload(left: dict[str, Any], right: dict[str, Any]) -> bool:
        """Capture/generation timestamps may differ on an idempotent retry."""

        left_copy = dict(left)
        right_copy = dict(right)
        for volatile in ("captured_at", "created_at"):
            left_copy.pop(volatile, None)
            right_copy.pop(volatile, None)
        return canonical_json(left_copy) == canonical_json(right_copy)

    def _append_payloads(
        self, path: Path, payloads: Iterable[dict[str, Any]]
    ) -> AppendResult:
        self.initialize()
        payload_list = list(payloads)
        if not payload_list:
            return AppendResult(0, 0, ())
        with file_lock(self.lock_path):
            _, previous_hash = self._verify_envelopes(path)
            existing = self._payloads_by_id(path)
            added_ids: list[str] = []
            duplicates = 0
            pending: list[dict[str, Any]] = []
            for payload in payload_list:
                record_id = str(payload["id"])
                if record_id in existing:
                    if not self._equivalent_payload(existing[record_id], payload):
                        raise IntegrityError(
                            f"Record {record_id} reuses a stable source ID with different content"
                        )
                    duplicates += 1
                    continue
                existing[record_id] = payload
                pending.append(payload)
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                for payload in pending:
                    record_id = str(payload["id"])
                    envelope = self._envelope(payload, previous_hash)
                    handle.write(canonical_json(envelope) + "\n")
                    previous_hash = envelope["record_hash"]
                    added_ids.append(record_id)
                handle.flush()
                os.fsync(handle.fileno())
            self._write_manifest()
        return AppendResult(len(added_ids), duplicates, tuple(added_ids))

    def append_raw(self, events: Iterable[RawEvent]) -> AppendResult:
        event_list = list(events)
        for event in event_list:
            event.validate()
            reject_secrets(event.content)
        return self._append_payloads(
            self.raw_path, (event.to_dict() for event in event_list)
        )

    def record_import(
        self,
        *,
        source_sha256: str,
        source_file_name: str,
        provider: str,
        raw_event_ids: Iterable[str],
    ) -> AppendResult:
        event_ids = sorted(set(raw_event_ids))
        if len(source_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in source_sha256
        ):
            raise IntegrityError("source_sha256 must be a lowercase SHA-256 hex digest")
        known_raw_ids = {event.id for event in self.iter_raw()}
        missing = set(event_ids) - known_raw_ids
        if missing:
            raise IntegrityError(f"Cannot record import; missing raw events: {missing}")
        payload = {
            "schema_version": "1.0",
            "id": stable_id(
                "import", {"source_sha256": source_sha256, "provider": provider}
            ),
            "source_sha256": source_sha256,
            "source_file_name": source_file_name,
            "provider": provider,
            "captured_at": utc_now(),
            "raw_event_ids": event_ids,
        }
        return self._append_payloads(self.import_manifest_path, [payload])

    def append_derived(self, records: Iterable[DerivedRecord]) -> AppendResult:
        record_list = list(records)
        raw_ids = {event.id for event in self.iter_raw()}
        for record in record_list:
            record.validate()
            reject_secrets(
                "\n".join(
                    [
                        record.summary,
                        *record.facts,
                        *record.decisions,
                        *record.corrections,
                        *record.preferences,
                        *(str(claim["text"]) for claim in record.claims),
                    ]
                )
            )
            missing = set(record.raw_event_ids) - raw_ids
            if missing:
                raise IntegrityError(
                    f"Cannot append {record.id}; missing raw events: {missing}"
                )
        return self._append_payloads(
            self.derived_path, (record.to_dict() for record in record_list)
        )

    def iter_raw(self) -> Iterator[RawEvent]:
        if not self.raw_path.exists():
            return
        for envelope in read_jsonl(self.raw_path):
            yield RawEvent.from_dict(envelope["payload"])

    def iter_derived(self) -> Iterator[DerivedRecord]:
        if not self.derived_path.exists():
            return
        for envelope in read_jsonl(self.derived_path):
            yield DerivedRecord.from_dict(envelope["payload"])

    def grouped_raw(self) -> dict[str, list[RawEvent]]:
        groups: dict[str, list[RawEvent]] = {}
        for event in self.iter_raw():
            groups.setdefault(event.conversation_id, []).append(event)
        for events in groups.values():
            events.sort(key=lambda event: (event.occurred_at, event.source_record_id))
        return groups

    def write_profile(self, value: dict[str, Any], markdown: str) -> None:
        self.initialize()
        atomic_write_text(
            self.profile_json_path,
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        )
        atomic_write_text(self.profile_markdown_path, markdown.rstrip() + "\n")

    def write_context(
        self, name: str, value: dict[str, Any], markdown: str
    ) -> tuple[Path, Path]:
        self.initialize()
        json_path = self.context_dir / f"{name}.json"
        markdown_path = self.context_dir / f"{name}.md"
        atomic_write_text(
            json_path, json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )
        atomic_write_text(markdown_path, markdown.rstrip() + "\n")
        return json_path, markdown_path
