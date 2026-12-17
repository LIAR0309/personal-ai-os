"""Canonical, provider-neutral records for raw and derived memory."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, ClassVar

from .errors import ValidationError
from .utils import sha256_text, stable_id, utc_now


ACTORS = {"user", "assistant", "system", "tool"}
EVENT_TYPES = {"message", "correction", "decision", "activity"}
SENSITIVITIES = {"public", "private", "restricted"}
CONSENTS = {"local-only", "cloud-allowed"}
DERIVED_KINDS = {"summary", "memory", "profile-signal", "decision"}


def _valid_timestamp(value: str) -> bool:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except (TypeError, ValueError):
        return False


@dataclass(slots=True)
class RawEvent:
    schema_version: str
    id: str
    source: str
    source_record_id: str
    conversation_id: str
    occurred_at: str
    captured_at: str
    actor: str
    event_type: str
    content: str
    content_sha256: str
    sensitivity: str = "private"
    consent: str = "local-only"
    metadata: dict[str, Any] = field(default_factory=dict)
    immutable: bool = True

    CURRENT_VERSION: ClassVar[str] = "1.0"

    @classmethod
    def create(
        cls,
        *,
        source: str,
        source_record_id: str,
        conversation_id: str,
        occurred_at: str,
        actor: str,
        content: str,
        event_type: str = "message",
        sensitivity: str = "private",
        consent: str = "local-only",
        metadata: dict[str, Any] | None = None,
        captured_at: str | None = None,
    ) -> "RawEvent":
        original_content = content
        identity = {
            "source": source,
            "source_record_id": source_record_id,
            "conversation_id": conversation_id,
        }
        record = cls(
            schema_version=cls.CURRENT_VERSION,
            id=stable_id("raw", identity),
            source=source.strip(),
            source_record_id=source_record_id.strip(),
            conversation_id=conversation_id.strip(),
            occurred_at=occurred_at,
            captured_at=captured_at or utc_now(),
            actor=actor,
            event_type=event_type,
            content=original_content,
            content_sha256=sha256_text(original_content),
            sensitivity=sensitivity,
            consent=consent,
            metadata=metadata or {},
        )
        record.validate()
        return record

    def validate(self) -> None:
        required = (
            self.id,
            self.source,
            self.source_record_id,
            self.conversation_id,
            self.content,
        )
        if not all(required) or not self.content.strip():
            raise ValidationError("Raw event required fields cannot be empty")
        if self.actor not in ACTORS:
            raise ValidationError(f"Unsupported actor: {self.actor}")
        if self.event_type not in EVENT_TYPES:
            raise ValidationError(f"Unsupported event type: {self.event_type}")
        if self.sensitivity not in SENSITIVITIES:
            raise ValidationError(f"Unsupported sensitivity: {self.sensitivity}")
        if self.consent not in CONSENTS:
            raise ValidationError(f"Unsupported consent: {self.consent}")
        if not _valid_timestamp(self.occurred_at) or not _valid_timestamp(
            self.captured_at
        ):
            raise ValidationError(
                "occurred_at and captured_at must be ISO-8601 timestamps"
            )
        if self.content_sha256 != sha256_text(self.content):
            raise ValidationError("content_sha256 does not match content")
        if not self.immutable:
            raise ValidationError("Raw events must be immutable")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "RawEvent":
        record = cls(**value)
        record.validate()
        return record


@dataclass(slots=True)
class DerivedRecord:
    schema_version: str
    id: str
    kind: str
    conversation_id: str
    raw_event_ids: list[str]
    summary: str
    facts: list[str]
    decisions: list[str]
    corrections: list[str]
    preferences: list[str]
    claims: list[dict[str, Any]]
    tags: list[str]
    confidence: float
    provider: str
    model: str
    created_at: str
    sensitivity: str
    provenance: str = "derived"

    CURRENT_VERSION: ClassVar[str] = "1.0"

    @classmethod
    def create(
        cls,
        *,
        conversation_id: str,
        raw_event_ids: list[str],
        summary: str,
        facts: list[str] | None = None,
        decisions: list[str] | None = None,
        corrections: list[str] | None = None,
        preferences: list[str] | None = None,
        claims: list[dict[str, Any]] | None = None,
        tags: list[str] | None = None,
        confidence: float = 0.5,
        provider: str = "heuristic",
        model: str = "deterministic-v2",
        sensitivity: str = "private",
        kind: str = "summary",
    ) -> "DerivedRecord":
        identity = {
            "conversation_id": conversation_id,
            "raw_event_ids": sorted(raw_event_ids),
            "provider": provider,
            "model": model,
            "kind": kind,
        }
        record = cls(
            schema_version=cls.CURRENT_VERSION,
            id=stable_id("derived", identity),
            kind=kind,
            conversation_id=conversation_id,
            raw_event_ids=list(raw_event_ids),
            summary=summary.strip(),
            facts=facts or [],
            decisions=decisions or [],
            corrections=corrections or [],
            preferences=preferences or [],
            claims=claims or [],
            tags=sorted(set(tags or [])),
            confidence=float(confidence),
            provider=provider,
            model=model,
            created_at=utc_now(),
            sensitivity=sensitivity,
        )
        record.validate()
        return record

    def validate(self) -> None:
        if self.kind not in DERIVED_KINDS:
            raise ValidationError(f"Unsupported derived kind: {self.kind}")
        if not self.raw_event_ids:
            raise ValidationError("Derived records require at least one raw_event_id")
        if not self.summary:
            raise ValidationError("Derived summary cannot be empty")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValidationError("confidence must be between 0.0 and 1.0")
        if self.sensitivity not in SENSITIVITIES:
            raise ValidationError(f"Unsupported sensitivity: {self.sensitivity}")
        for claim in self.claims:
            required = {
                "text",
                "category",
                "provenance",
                "source_event_ids",
                "confidence",
                "state",
            }
            if set(claim) != required:
                raise ValidationError(
                    "Every claim must contain the canonical claim fields"
                )
            if claim["category"] not in {
                "fact",
                "decision",
                "correction",
                "preference",
                "inference",
            }:
                raise ValidationError(
                    f"Unsupported claim category: {claim['category']}"
                )
            if claim["provenance"] not in {"explicit", "observed", "inferred"}:
                raise ValidationError(
                    f"Unsupported claim provenance: {claim['provenance']}"
                )
            if not set(claim["source_event_ids"]).issubset(self.raw_event_ids):
                raise ValidationError(
                    "Claim source_event_ids must be a subset of raw_event_ids"
                )
            if not 0.0 <= float(claim["confidence"]) <= 1.0:
                raise ValidationError("Claim confidence must be between 0.0 and 1.0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "DerivedRecord":
        record = cls(**value)
        record.validate()
        return record
