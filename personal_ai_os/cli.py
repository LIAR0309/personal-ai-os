"""Command-line interface for the Personal AI OS beta."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .audit import audit_store
from .config import DEFAULT_CONFIG, load_settings
from .context import build_context_pack
from .errors import PersonalAIError
from .importers import import_file
from .pipeline import (
    provider_from_settings,
    rebuild_profile,
    run_pipeline,
    summarize_pending,
)
from .policy import RiskInput, assess_change
from .search import SearchIndex
from .storage import DataStore
from .utils import atomic_write_text


def _print(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def _settings(args: argparse.Namespace):
    return load_settings(
        Path(args.vault), Path(args.config).resolve() if args.config else None
    )


def command_init(args: argparse.Namespace) -> int:
    vault = Path(args.vault).resolve()
    config_path = (
        Path(args.config).resolve()
        if args.config
        else vault / "config" / "personal-ai-os.toml"
    )
    if not config_path.exists():
        atomic_write_text(config_path, DEFAULT_CONFIG)
    settings = load_settings(vault, config_path)
    store = DataStore(settings.data_root)
    store.initialize()
    _print(
        {
            "ok": True,
            "vault_root": vault,
            "data_root": settings.data_root,
            "config": config_path,
        }
    )
    return 0


def command_import(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    result = import_file(
        Path(args.path),
        provider=args.provider,
        sensitivity=args.sensitivity,
        consent=args.consent,
    )
    appended = store.append_raw(result.events)
    manifest = store.record_import(
        source_sha256=result.source_sha256,
        source_file_name=Path(result.source_path).name,
        provider=result.provider,
        raw_event_ids=[event.id for event in result.events],
    )
    _print(
        {
            "ok": True,
            "source_path": result.source_path,
            "source_sha256": result.source_sha256,
            "provider": result.provider,
            "parsed": len(result.events),
            "events": asdict(appended),
            "manifest": asdict(manifest),
        }
    )
    return 0


def command_summarize(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    provider = provider_from_settings(settings, args.provider)
    result = summarize_pending(store, provider)
    _print(
        {
            "ok": True,
            "provider": provider.name,
            "model": provider.model,
            **asdict(result),
        }
    )
    return 0


def command_index(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    count = SearchIndex(store.index_path).rebuild(store)
    _print({"ok": True, "indexed_documents": count, "index": store.index_path})
    return 0


def command_search(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    index = SearchIndex(store.index_path)
    results = index.search(
        args.query,
        limit=args.limit,
        allowed_sensitivity=tuple(
            args.sensitivity or settings.context_allowed_sensitivity
        ),
    )
    _print(
        {"ok": True, "query": args.query, "results": [asdict(item) for item in results]}
    )
    return 0


def command_context(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    index = SearchIndex(store.index_path)
    name, value, markdown = build_context_pack(
        index,
        query=args.query,
        provider=args.provider,
        max_chars=args.max_chars or settings.context_max_chars,
        allowed_sensitivity=tuple(
            args.sensitivity or settings.context_allowed_sensitivity
        ),
    )
    json_path, markdown_path = store.write_context(name, value, markdown)
    _print(
        {
            "ok": True,
            "items": len(value["items"]),
            "json": json_path,
            "markdown": markdown_path,
        }
    )
    return 0


def command_profile(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    count = rebuild_profile(store)
    _print(
        {
            "ok": True,
            "source_records": count,
            "json": store.profile_json_path,
            "markdown": store.profile_markdown_path,
        }
    )
    return 0


def command_audit(args: argparse.Namespace) -> int:
    settings = _settings(args)
    result = audit_store(DataStore(settings.data_root))
    _print(result)
    return 0 if result["ok"] else 2


def command_status(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = DataStore(settings.data_root)
    store.initialize()
    result = audit_store(store)
    _print(
        {
            "ok": result["ok"],
            "data_root": store.root,
            "raw_events": result.get("integrity", {}).get("raw_count", 0)
            if result.get("integrity")
            else 0,
            "derived_records": result.get("integrity", {}).get("derived_count", 0)
            if result.get("integrity")
            else 0,
            "indexed_documents": result["index"]["documents"],
            "profile_exists": store.profile_json_path.exists(),
        }
    )
    return 0 if result["ok"] else 2


def command_pipeline(args: argparse.Namespace) -> int:
    settings = _settings(args)
    result = run_pipeline(
        settings,
        Path(args.path),
        import_provider=args.provider,
        summary_provider=args.summary_provider,
        sensitivity=args.sensitivity,
        consent=args.consent,
    )
    _print(
        {
            "ok": result.audit["ok"],
            "import": asdict(result.import_result),
            "import_manifest": asdict(result.import_manifest_result),
            "summary": asdict(result.summary_result),
            "indexed_documents": result.indexed_documents,
            "profile_records": result.profile_records,
            "audit": result.audit,
        }
    )
    return 0 if result.audit["ok"] else 2


def command_assess(args: argparse.Namespace) -> int:
    value = RiskInput(
        destructive=args.destructive,
        data_loss=args.data_loss,
        security_incident=args.security_incident,
        privacy_incident=args.privacy_incident,
        expands_external_send=args.external_send,
        exceeds_budget_or_authority=args.exceeds_authority,
        breaking_change=args.breaking_change,
        reversible_internal_change=args.reversible_internal,
    )
    _print(asdict(assess_change(value)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="personal-ai-os", description="Local-first Personal AI OS beta"
    )
    parser.add_argument("--vault", default=".", help="Obsidian Vault root")
    parser.add_argument("--config", help="TOML config path")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "init", help="Create local data directories and a safe default config"
    ).set_defaults(func=command_init)

    def import_arguments(target: argparse.ArgumentParser) -> None:
        target.add_argument("path")
        target.add_argument(
            "--provider",
            choices=["auto", "generic", "chatgpt", "claude"],
            default="auto",
        )
        target.add_argument(
            "--sensitivity",
            choices=["public", "private", "restricted"],
            default="private",
        )
        target.add_argument(
            "--consent", choices=["local-only", "cloud-allowed"], default="local-only"
        )

    import_parser = sub.add_parser(
        "import", help="Import without modifying the source file"
    )
    import_arguments(import_parser)
    import_parser.set_defaults(func=command_import)

    summarize = sub.add_parser(
        "summarize", help="Create derived summaries for pending conversations"
    )
    summarize.add_argument("--provider", choices=["heuristic", "ollama"])
    summarize.set_defaults(func=command_summarize)

    sub.add_parser("index", help="Rebuild the SQLite FTS5 index").set_defaults(
        func=command_index
    )

    search = sub.add_parser("search", help="Search raw and derived records")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    search.add_argument(
        "--sensitivity", action="append", choices=["public", "private", "restricted"]
    )
    search.set_defaults(func=command_search)

    context = sub.add_parser("context", help="Create a provider-neutral context pack")
    context.add_argument("query")
    context.add_argument("--provider", default="generic")
    context.add_argument("--max-chars", type=int)
    context.add_argument(
        "--sensitivity", action="append", choices=["public", "private", "restricted"]
    )
    context.set_defaults(func=command_context)

    sub.add_parser(
        "profile", help="Rebuild transparent profile candidates"
    ).set_defaults(func=command_profile)
    sub.add_parser(
        "audit", help="Verify integrity, provenance, secrets, and index health"
    ).set_defaults(func=command_audit)
    sub.add_parser("status", help="Show local beta status").set_defaults(
        func=command_status
    )

    pipeline = sub.add_parser(
        "pipeline", help="Run import, summarize, index, profile, and audit"
    )
    import_arguments(pipeline)
    pipeline.add_argument("--summary-provider", choices=["heuristic", "ollama"])
    pipeline.set_defaults(func=command_pipeline)

    assess = sub.add_parser(
        "assess", help="Classify a proposed change as LOW/MEDIUM/HIGH/CRITICAL"
    )
    for option in (
        "destructive",
        "data-loss",
        "security-incident",
        "privacy-incident",
        "external-send",
        "exceeds-authority",
        "breaking-change",
        "reversible-internal",
    ):
        assess.add_argument(f"--{option}", action="store_true")
    assess.set_defaults(func=command_assess)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (PersonalAIError, ValueError, TimeoutError) as exc:
        print(
            json.dumps(
                {"ok": False, "error": type(exc).__name__, "message": str(exc)},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
