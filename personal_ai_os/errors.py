"""Domain errors with stable meanings for CLI and tests."""


class PersonalAIError(Exception):
    """Base error for expected Personal AI OS failures."""


class ValidationError(PersonalAIError):
    """Input does not satisfy the canonical schema."""


class SecurityError(PersonalAIError):
    """Input contains prohibited secret material or violates a send policy."""


class IntegrityError(PersonalAIError):
    """An append-only log failed its integrity chain verification."""


class ProviderError(PersonalAIError):
    """An analysis provider failed or returned an invalid response."""
