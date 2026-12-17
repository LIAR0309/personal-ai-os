"""TOML configuration with privacy-safe defaults."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import ValidationError


@dataclass(frozen=True, slots=True)
class Settings:
    vault_root: Path
    data_root: Path
    summary_provider: str = "heuristic"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:1.7b"
    allow_cloud_processing: bool = False
    context_max_chars: int = 12_000
    context_allowed_sensitivity: tuple[str, ...] = ("public", "private")


DEFAULT_CONFIG = """# Personal AI OS beta configuration (contains no credentials)
version = 1
data_root = "personal-ai-os-data"

[summary]
provider = "heuristic"
ollama_url = "http://127.0.0.1:11434"
ollama_model = "qwen3:1.7b"

[privacy]
allow_cloud_processing = false

[context]
max_chars = 12000
allowed_sensitivity = ["public", "private"]
"""


def _section(value: dict[str, Any], key: str) -> dict[str, Any]:
    section = value.get(key, {})
    if not isinstance(section, dict):
        raise ValidationError(f"Config section [{key}] must be a table")
    return section


def load_settings(vault_root: Path, config_path: Path | None = None) -> Settings:
    vault_root = vault_root.resolve()
    config_path = config_path or vault_root / "config" / "personal-ai-os.toml"
    values: dict[str, Any] = {}
    if config_path.exists():
        with config_path.open("rb") as handle:
            values = tomllib.load(handle)
    summary = _section(values, "summary")
    privacy = _section(values, "privacy")
    context = _section(values, "context")
    data_root_value = str(values.get("data_root", "personal-ai-os-data"))
    data_root = Path(data_root_value)
    if not data_root.is_absolute():
        data_root = vault_root / data_root
    allowed = tuple(context.get("allowed_sensitivity", ["public", "private"]))
    if not allowed:
        raise ValidationError("context.allowed_sensitivity cannot be empty")
    if any(item not in {"public", "private", "restricted"} for item in allowed):
        raise ValidationError(
            "context.allowed_sensitivity contains an unsupported value"
        )
    return Settings(
        vault_root=vault_root,
        data_root=data_root.resolve(),
        summary_provider=str(summary.get("provider", "heuristic")),
        ollama_url=str(summary.get("ollama_url", "http://127.0.0.1:11434")).rstrip("/"),
        ollama_model=str(summary.get("ollama_model", "qwen3:1.7b")),
        allow_cloud_processing=bool(privacy.get("allow_cloud_processing", False)),
        context_max_chars=int(context.get("max_chars", 12_000)),
        context_allowed_sensitivity=allowed,
    )
