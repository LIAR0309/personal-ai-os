"""Secret detection and data-egress policy enforcement."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import SecurityError
from .models import RawEvent


@dataclass(frozen=True, slots=True)
class Finding:
    kind: str
    severity: str
    message: str


SECRET_PATTERNS = {
    "private-key": re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
    "aws-access-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github-token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "openai-key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "slack-token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "jwt": re.compile(
        r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
    ),
}

SENSITIVE_PATTERNS = {
    "email": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    "jp-phone": re.compile(
        r"(?<!\d)(?:\+?81[- ]?|0)\d{1,4}[- ]?\d{1,4}[- ]?\d{3,4}(?!\d)"
    ),
}


def scan_text(text: str) -> list[Finding]:
    findings: list[Finding] = []
    for kind, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            findings.append(
                Finding(kind, "error", f"Prohibited secret pattern detected: {kind}")
            )
    for kind, pattern in SENSITIVE_PATTERNS.items():
        if pattern.search(text):
            findings.append(
                Finding(kind, "warning", f"Personal-data pattern detected: {kind}")
            )
    return findings


def reject_secrets(text: str) -> None:
    errors = [finding for finding in scan_text(text) if finding.severity == "error"]
    if errors:
        raise SecurityError("; ".join(finding.message for finding in errors))


def assert_cloud_allowed(events: list[RawEvent]) -> None:
    blocked = [
        event.id
        for event in events
        if event.consent != "cloud-allowed" or event.sensitivity == "restricted"
    ]
    if blocked:
        raise SecurityError(
            "Cloud processing is not authorized for raw events: "
            + ", ".join(blocked[:5])
        )
    for event in events:
        reject_secrets(event.content)
