"""Replaceable analysis providers and provenance-preserving summarization."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from .errors import ProviderError
from .models import DerivedRecord, RawEvent
from .security import assert_cloud_allowed


class AnalysisProvider(Protocol):
    name: str
    model: str
    is_cloud: bool

    def analyze(self, events: list[RawEvent]) -> dict[str, Any]: ...


def _sentences(text: str) -> list[str]:
    values = re.split(r"(?<=[。.!?！？])\s+|\n+", text.strip())
    return [value.strip() for value in values if value.strip()]


def _unique(values: list[str], limit: int = 8) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        key = value.casefold()
        if key not in seen:
            seen.add(key)
            output.append(value)
        if len(output) >= limit:
            break
    return output


@dataclass(slots=True)
class HeuristicProvider:
    """Deterministic offline baseline; safe when no model runtime is installed."""

    name: str = "heuristic"
    model: str = "deterministic-v2"
    is_cloud: bool = False

    DECISION = re.compile(
        r"(決め|採用|確定|方針|選ぶ|使うことに|\bdecision\s*:|\bdecided\b|\bchoose\b|\bwill use\b)",
        re.IGNORECASE,
    )
    CORRECTION = re.compile(
        r"(訂正|違う|ではなく|修正|撤回|correction|actually|not .+ but)", re.IGNORECASE
    )
    PREFERENCE = re.compile(
        r"(好み|好き|嫌い|重視|優先|したい|避け|prefer|like|dislike|want|avoid)",
        re.IGNORECASE,
    )

    def analyze(self, events: list[RawEvent]) -> dict[str, Any]:
        lines = [f"{event.actor}: {event.content}" for event in events]
        user_sentences: list[str] = []
        decisions: list[str] = []
        corrections: list[str] = []
        preferences: list[str] = []
        tags: set[str] = set()
        for event in events:
            for sentence in _sentences(event.content):
                if event.actor == "user" and not sentence.endswith(("?", "？")):
                    user_sentences.append(sentence)
                if event.actor == "user" and (
                    event.event_type == "decision" or self.DECISION.search(sentence)
                ):
                    decisions.append(sentence)
                if event.actor == "user" and (
                    event.event_type == "correction" or self.CORRECTION.search(sentence)
                ):
                    corrections.append(sentence)
                if event.actor == "user" and self.PREFERENCE.search(sentence):
                    preferences.append(sentence)
                for keyword, tag in {
                    "privacy": "privacy",
                    "プライバシー": "privacy",
                    "security": "security",
                    "安全": "security",
                    "project": "project",
                    "プロジェクト": "project",
                    "memory": "memory",
                    "記憶": "memory",
                    "decision": "decision",
                    "決定": "decision",
                }.items():
                    if keyword.casefold() in sentence.casefold():
                        tags.add(tag)
        preview = " / ".join(lines[:6])
        if len(preview) > 1_200:
            preview = preview[:1_197] + "..."
        return {
            "summary": preview or "No textual content.",
            "facts": _unique(user_sentences, 8),
            "decisions": _unique(decisions, 8),
            "corrections": _unique(corrections, 8),
            "preferences": _unique(preferences, 8),
            "tags": sorted(tags),
            "confidence": 0.65,
        }


@dataclass(slots=True)
class OllamaProvider:
    base_url: str
    model: str
    timeout: float = 60.0
    name: str = "ollama"
    is_cloud: bool = False

    def analyze(self, events: list[RawEvent]) -> dict[str, Any]:
        transcript = "\n".join(f"[{event.actor}] {event.content}" for event in events)
        prompt = (
            "Return only JSON with keys summary, facts, decisions, corrections, preferences, tags, confidence. "
            "Separate explicit user claims from inference, do not invent facts, and keep Japanese text when present.\n\n"
            + transcript
        )
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/api/generate",
            data=json.dumps(
                {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
            parsed = json.loads(result["response"])
        except (
            urllib.error.URLError,
            TimeoutError,
            KeyError,
            json.JSONDecodeError,
        ) as exc:
            raise ProviderError(f"Ollama analysis failed: {exc}") from exc
        required = {
            "summary",
            "facts",
            "decisions",
            "corrections",
            "preferences",
            "tags",
            "confidence",
        }
        if not isinstance(parsed, dict) or not required.issubset(parsed):
            raise ProviderError("Ollama returned an invalid analysis object")
        return parsed


@dataclass(slots=True)
class CloudHTTPProvider:
    """Extension boundary for cloud adapters; never sends data without per-record consent."""

    endpoint: str
    model: str
    name: str = "cloud-http"
    is_cloud: bool = True

    def analyze(self, events: list[RawEvent]) -> dict[str, Any]:
        assert_cloud_allowed(events)
        raise ProviderError(
            "CloudHTTPProvider is an adapter boundary only; configure a reviewed vendor-specific implementation"
        )


def summarize_conversation(
    events: list[RawEvent], provider: AnalysisProvider
) -> DerivedRecord:
    if not events:
        raise ProviderError("Cannot summarize an empty conversation")
    if provider.is_cloud:
        assert_cloud_allowed(events)
    result = provider.analyze(events)
    sensitivity = (
        "restricted"
        if any(event.sensitivity == "restricted" for event in events)
        else "private"
    )
    if all(event.sensitivity == "public" for event in events):
        sensitivity = "public"
    confidence = float(result.get("confidence", 0.5))

    def claim_sources(text: str) -> list[str]:
        return [
            event.id
            for event in events
            if event.actor == "user" and text in event.content
        ]

    def decision_state(text: str) -> str:
        lowered = text.casefold()
        if any(marker in lowered for marker in ("却下", "reject", "not adopt")):
            return "rejected"
        if any(marker in lowered for marker in ("撤回", "withdraw", "revoke")):
            return "withdrawn"
        if any(marker in lowered for marker in ("提案", "候補", "maybe", "propose")):
            return "proposed"
        return "confirmed"

    claims: list[dict[str, Any]] = []
    categories = {
        "facts": "fact",
        "decisions": "decision",
        "corrections": "correction",
        "preferences": "preference",
    }
    for result_key, category in categories.items():
        for value in result.get(result_key, []):
            text = str(value)
            sources = claim_sources(text)
            claims.append(
                {
                    "text": text,
                    "category": category,
                    "provenance": "explicit" if sources else "inferred",
                    "source_event_ids": sources or [event.id for event in events],
                    "confidence": confidence if sources else min(confidence, 0.5),
                    "state": decision_state(text)
                    if category == "decision"
                    else "current",
                }
            )
    return DerivedRecord.create(
        conversation_id=events[0].conversation_id,
        raw_event_ids=[event.id for event in events],
        summary=str(result["summary"]),
        facts=[str(item) for item in result.get("facts", [])],
        decisions=[str(item) for item in result.get("decisions", [])],
        corrections=[str(item) for item in result.get("corrections", [])],
        preferences=[str(item) for item in result.get("preferences", [])],
        claims=claims,
        tags=[str(item) for item in result.get("tags", [])],
        confidence=confidence,
        provider=provider.name,
        model=provider.model,
        sensitivity=sensitivity,
    )
