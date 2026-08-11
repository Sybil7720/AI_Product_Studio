"""Small provider contract shared by Mock and future real rewrite providers."""

from typing import Any, Protocol, TypedDict


class RewriteProviderResult(TypedDict):
    output: Any
    provider: str
    model: str
    usage: dict
    request_id: str
    latency_ms: float | None


class RewriteProvider(Protocol):
    def rewrite(self, input_envelope: dict) -> RewriteProviderResult:
        """Return one structured rewrite response without touching product files."""
