"""Read-only import adapters for generic, ChatGPT, and Claude exports."""

from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .errors import ValidationError
from .models import RawEvent
from .security import reject_secrets
from .utils import utc_now


@dataclass(frozen=True, slots=True)
class ImportResult:
    events: tuple[RawEvent, ...]
    source_sha256: str
    source_path: str
    provider: str


def _timestamp(value: Any, fallback_index: int = 0) -> str:
    if isinstance(value, (int, float)):
        return (
            datetime.fromtimestamp(value, timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
    if isinstance(value, str) and value:
        try:
            return (
                datetime.fromisoformat(value.replace("Z", "+00:00"))
                .isoformat()
                .replace("+00:00", "Z")
            )
        except ValueError:
            pass
    base = datetime(1970, 1, 1, tzinfo=timezone.utc).timestamp() + fallback_index
    return datetime.fromtimestamp(base, timezone.utc).isoformat().replace("+00:00", "Z")


def _actor(value: str) -> str:
    normalized = value.lower().strip()
    return {"human": "user", "model": "assistant"}.get(
        normalized,
        normalized
        if normalized in {"user", "assistant", "system", "tool"}
        else "system",
    )


def _content(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(part) for part in value if part is not None)
    if isinstance(value, dict):
        if isinstance(value.get("parts"), list):
            return _content(value["parts"])
        if "text" in value:
            return str(value["text"])
    return str(value) if value is not None else ""


def _event(
    *,
    provider: str,
    source_name: str,
    conversation_id: str,
    message_id: str,
    actor: str,
    content: str,
    occurred_at: str,
    metadata: dict[str, Any] | None = None,
    event_type: str | None = None,
    sensitivity: str,
    consent: str,
) -> RawEvent:
    reject_secrets(content)
    normalized_actor = _actor(actor)
    selected_event_type = event_type or (
        "activity" if normalized_actor == "tool" else "message"
    )
    if event_type is None and normalized_actor == "user":
        if any(
            marker in content.casefold()
            for marker in ("訂正", "違う", "ではなく", "correction", "actually")
        ):
            selected_event_type = "correction"
        elif any(
            marker in content.casefold()
            for marker in ("決定", "確定", "decision:", "decided")
        ):
            selected_event_type = "decision"
    return RawEvent.create(
        source=provider
        if provider in {"chatgpt", "claude"}
        else f"{provider}:{source_name}",
        source_record_id=message_id,
        conversation_id=conversation_id,
        occurred_at=occurred_at,
        actor=normalized_actor,
        content=content,
        event_type=selected_event_type,
        metadata=metadata,
        sensitivity=sensitivity,
        consent=consent,
    )


def _parse_chatgpt(
    data: Any, source_name: str, sensitivity: str, consent: str
) -> list[RawEvent]:
    conversations = (
        data if isinstance(data, list) else data.get("conversations", [data])
    )
    output: list[RawEvent] = []
    for conversation_index, conversation in enumerate(conversations):
        if not isinstance(conversation, dict):
            continue
        conversation_id = str(
            conversation.get("id")
            or conversation.get("conversation_id")
            or f"chatgpt-{conversation_index}"
        )
        mapping = conversation.get("mapping")
        if isinstance(mapping, dict):
            messages: list[dict[str, Any]] = []
            for node_id, node in mapping.items():
                if not isinstance(node, dict) or not isinstance(
                    node.get("message"), dict
                ):
                    continue
                message = dict(node["message"])
                message.setdefault("id", node_id)
                messages.append(message)
            messages.sort(
                key=lambda item: (
                    _timestamp(item.get("create_time", item.get("created_at"))),
                    str(item.get("id", "")),
                )
            )
        else:
            messages = conversation.get("messages", [])
        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                continue
            content = _content(message.get("content", message.get("text", "")))
            if not content.strip():
                continue
            author = message.get("author", {})
            role = (
                author.get("role", "system")
                if isinstance(author, dict)
                else message.get("role", "system")
            )
            message_id = str(message.get("id") or f"{conversation_id}-{index}")
            output.append(
                _event(
                    provider="chatgpt",
                    source_name=source_name,
                    conversation_id=conversation_id,
                    message_id=message_id,
                    actor=str(role),
                    content=content,
                    occurred_at=_timestamp(
                        message.get("create_time", message.get("created_at")), index
                    ),
                    metadata={"title": conversation.get("title", "")},
                    sensitivity=sensitivity,
                    consent=consent,
                )
            )
    return output


def _parse_claude(
    data: Any, source_name: str, sensitivity: str, consent: str
) -> list[RawEvent]:
    conversations = (
        data if isinstance(data, list) else data.get("conversations", [data])
    )
    output: list[RawEvent] = []
    for conversation_index, conversation in enumerate(conversations):
        if not isinstance(conversation, dict):
            continue
        conversation_id = str(
            conversation.get("uuid")
            or conversation.get("id")
            or f"claude-{conversation_index}"
        )
        messages = conversation.get("chat_messages", conversation.get("messages", []))
        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                continue
            content = _content(message.get("text", message.get("content", "")))
            if not content.strip():
                continue
            output.append(
                _event(
                    provider="claude",
                    source_name=source_name,
                    conversation_id=conversation_id,
                    message_id=str(
                        message.get("uuid")
                        or message.get("id")
                        or f"{conversation_id}-{index}"
                    ),
                    actor=str(message.get("sender", message.get("role", "system"))),
                    content=content,
                    occurred_at=_timestamp(
                        message.get("created_at", message.get("timestamp")), index
                    ),
                    metadata={
                        "title": conversation.get("name", conversation.get("title", ""))
                    },
                    sensitivity=sensitivity,
                    consent=consent,
                )
            )
    return output


def _generic_messages(
    data: Any,
) -> Iterable[tuple[str, list[dict[str, Any]], dict[str, Any]]]:
    if isinstance(data, list):
        if all(
            isinstance(item, dict) and ("role" in item or "actor" in item)
            for item in data
        ):
            yield "generic-0", data, {}
        else:
            for index, item in enumerate(data):
                if isinstance(item, dict):
                    yield (
                        str(item.get("id") or f"generic-{index}"),
                        item.get("messages", [item]),
                        item,
                    )
    elif isinstance(data, dict):
        conversations = data.get("conversations")
        if isinstance(conversations, list):
            yield from _generic_messages(conversations)
        else:
            yield (
                str(data.get("conversation_id") or data.get("id") or "generic-0"),
                data.get("messages", [data]),
                data,
            )


def _parse_generic(
    data: Any, source_name: str, sensitivity: str, consent: str
) -> list[RawEvent]:
    output: list[RawEvent] = []
    for conversation_id, messages, conversation in _generic_messages(data):
        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                continue
            content = _content(message.get("content", message.get("text", "")))
            if not content.strip():
                continue
            output.append(
                _event(
                    provider="generic",
                    source_name=source_name,
                    conversation_id=conversation_id,
                    message_id=str(message.get("id") or f"{conversation_id}-{index}"),
                    actor=str(message.get("role", message.get("actor", "system"))),
                    content=content,
                    event_type=str(message["event_type"])
                    if message.get("event_type")
                    else None,
                    occurred_at=_timestamp(
                        message.get("created_at", message.get("timestamp")), index
                    ),
                    metadata={"title": conversation.get("title", "")},
                    sensitivity=sensitivity,
                    consent=consent,
                )
            )
    return output


def import_file(
    path: Path,
    *,
    provider: str = "auto",
    sensitivity: str = "private",
    consent: str = "local-only",
) -> ImportResult:
    path = path.resolve()
    if not path.is_file():
        raise ValidationError(f"Import file does not exist: {path}")
    raw_bytes = path.read_bytes()
    source_hash = hashlib.sha256(raw_bytes).hexdigest()
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt"}:
        selected = "generic"
        content = raw_bytes.decode("utf-8")
        events = [
            _event(
                provider="generic",
                source_name=path.name,
                conversation_id=f"document-{source_hash[:16]}",
                message_id=source_hash,
                actor="user",
                content=content,
                occurred_at=utc_now(),
                metadata={"document": True},
                sensitivity=sensitivity,
                consent=consent,
            )
        ]
    else:
        try:
            if suffix == ".jsonl":
                data = [
                    json.loads(line)
                    for line in raw_bytes.decode("utf-8").splitlines()
                    if line.strip()
                ]
            else:
                data = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(
                f"Unsupported or invalid import file: {path.name}: {exc}"
            ) from exc
        selected = provider
        if selected == "auto":
            sample = data[0] if isinstance(data, list) and data else data
            if (
                isinstance(sample, dict)
                and isinstance(sample.get("conversations"), list)
                and sample["conversations"]
            ):
                sample = sample["conversations"][0]
            if isinstance(sample, dict) and "mapping" in sample:
                selected = "chatgpt"
            elif isinstance(sample, dict) and "chat_messages" in sample:
                selected = "claude"
            else:
                selected = "generic"
        parsers = {
            "chatgpt": _parse_chatgpt,
            "claude": _parse_claude,
            "generic": _parse_generic,
        }
        if selected not in parsers:
            raise ValidationError(f"Unsupported provider: {selected}")
        events = parsers[selected](data, path.name, sensitivity, consent)
    if not events:
        raise ValidationError(f"No importable messages found in {path.name}")
    return ImportResult(tuple(events), source_hash, str(path), selected)
