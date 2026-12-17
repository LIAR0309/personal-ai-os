"""Idempotent end-to-end beta pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .audit import audit_store
from .config import Settings
from .errors import SecurityError
from .importers import import_file
from .profile import build_profile
from .search import SearchIndex
from .storage import AppendResult, DataStore
from .summary import (
    AnalysisProvider,
    HeuristicProvider,
    OllamaProvider,
    summarize_conversation,
)


@dataclass(frozen=True, slots=True)
class PipelineResult:
    import_result: AppendResult
    import_manifest_result: AppendResult
    summary_result: AppendResult
    indexed_documents: int
    profile_records: int
    audit: dict[str, Any]


def provider_from_settings(
    settings: Settings, override: str | None = None
) -> AnalysisProvider:
    selected = override or settings.summary_provider
    if selected == "heuristic":
        return HeuristicProvider()
    if selected == "ollama":
        hostname = (urlparse(settings.ollama_url).hostname or "").lower()
        is_remote = hostname not in {"127.0.0.1", "localhost", "::1"}
        if is_remote and not settings.allow_cloud_processing:
            raise SecurityError(
                "Non-local Ollama endpoint requires privacy.allow_cloud_processing=true"
            )
        return OllamaProvider(
            settings.ollama_url, settings.ollama_model, is_cloud=is_remote
        )
    raise ValueError(f"Unsupported summary provider: {selected}")


def summarize_pending(store: DataStore, provider: AnalysisProvider) -> AppendResult:
    existing = {record.id for record in store.iter_derived()}
    records = []
    for events in store.grouped_raw().values():
        record = summarize_conversation(events, provider)
        if record.id not in existing:
            records.append(record)
    return store.append_derived(records)


def rebuild_profile(store: DataStore) -> int:
    records = list(store.iter_derived())
    profile, markdown = build_profile(records)
    store.write_profile(profile, markdown)
    return len(records)


def run_pipeline(
    settings: Settings,
    source_path: Path,
    *,
    import_provider: str = "auto",
    summary_provider: str | None = None,
    sensitivity: str = "private",
    consent: str = "local-only",
) -> PipelineResult:
    store = DataStore(settings.data_root)
    store.initialize()
    imported = import_file(
        source_path, provider=import_provider, sensitivity=sensitivity, consent=consent
    )
    import_result = store.append_raw(imported.events)
    import_manifest_result = store.record_import(
        source_sha256=imported.source_sha256,
        source_file_name=Path(imported.source_path).name,
        provider=imported.provider,
        raw_event_ids=[event.id for event in imported.events],
    )
    provider = provider_from_settings(settings, summary_provider)
    summary_result = summarize_pending(store, provider)
    index = SearchIndex(store.index_path)
    indexed = index.rebuild(store)
    profile_count = rebuild_profile(store)
    audit = audit_store(store)
    return PipelineResult(
        import_result,
        import_manifest_result,
        summary_result,
        indexed,
        profile_count,
        audit,
    )
