"""Build a transparent, revisable profile from derived evidence."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import Any

from .models import DerivedRecord
from .utils import utc_now


def _rank(values: Iterable[str]) -> list[dict[str, Any]]:
    normalized: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for value in values:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        normalized.setdefault(key, cleaned)
        counts[key] += 1
    return [
        {"value": normalized[key], "evidence_count": count, "status": "candidate"}
        for key, count in counts.most_common()
    ]


def build_profile(records: Iterable[DerivedRecord]) -> tuple[dict[str, Any], str]:
    record_list = list(records)
    preferences = _rank(item for record in record_list for item in record.preferences)
    corrections = _rank(item for record in record_list for item in record.corrections)
    decisions = _rank(item for record in record_list for item in record.decisions)
    profile = {
        "schema_version": "1.0",
        "generated_at": utc_now(),
        "status": "hypothesis-set",
        "rule": "Candidates are not user-approved identity facts until explicitly confirmed.",
        "preferences": preferences,
        "corrections": corrections,
        "decision_patterns": decisions,
        "source_record_ids": [record.id for record in record_list],
    }
    lines = [
        "# Personal AI OS Profile Candidates",
        "",
        "> Generated hypotheses. Do not treat these as fixed personality or explicit user rules without confirmation.",
        "",
        "## Preferences",
        "",
    ]
    lines.extend(
        f"- {item['value']} _(evidence: {item['evidence_count']}, status: candidate)_"
        for item in preferences
    )
    if not preferences:
        lines.append("- No candidates yet.")
    lines.extend(["", "## Corrections", ""])
    lines.extend(
        f"- {item['value']} _(evidence: {item['evidence_count']})_"
        for item in corrections
    )
    if not corrections:
        lines.append("- No corrections yet.")
    lines.extend(["", "## Decision patterns", ""])
    lines.extend(
        f"- {item['value']} _(evidence: {item['evidence_count']})_"
        for item in decisions
    )
    if not decisions:
        lines.append("- No decision candidates yet.")
    return profile, "\n".join(lines) + "\n"
