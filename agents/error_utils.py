"""Safe error summaries for user-visible UI and persisted runtime status."""

import re


_SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;]+"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password)\s*[:=]\s*)[^\s,;&]+"),
    re.compile(r"\b(?:sk|sk-proj)-[A-Za-z0-9_-]{8,}\b"),
)
_ABSOLUTE_PATH = re.compile(r"(?<![\w])/(?:Users|home|private|tmp|var)/[^\s,;:'\"]+")
_URL_QUERY = re.compile(r"(https?://[^\s?#]+)(?:\?[^\s]*)?")


def _category(exc):
    explicit = getattr(exc, "category", None)
    if explicit:
        return sanitize_text(explicit, max_length=80).replace(" ", "_")
    name = exc.__class__.__name__.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status in {401, 403} or "auth" in name or "permission" in name:
        return "authentication_or_permission"
    if status == 429 or "ratelimit" in name:
        return "rate_limit"
    if status in {500, 502, 503, 504}:
        return "provider_unavailable"
    if "timeout" in name:
        return "timeout"
    if "connection" in name or "network" in name:
        return "network"
    if isinstance(exc, (FileNotFoundError, OSError)):
        return "local_io"
    if isinstance(exc, (ValueError, TypeError)):
        return "invalid_input"
    return "unexpected_error"


def sanitize_text(value, *, max_length=240):
    """Redact credentials, query strings, raw paths, and oversized payloads."""
    text = " ".join(str(value or "").split())
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda match: (match.group(1) if match.lastindex else "") + "[redacted]", text)
    text = _URL_QUERY.sub(r"\1?[redacted]", text)
    text = _ABSOLUTE_PATH.sub("[local path]", text)
    return text[:max_length] + ("…" if len(text) > max_length else "")


def safe_error(exc, *, provider="", developer=False):
    """Return a stable, non-secret error envelope without raw response bodies."""
    category = _category(exc)
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    retryable = category in {"rate_limit", "timeout", "network", "provider_unavailable"}
    summary = f"{provider + ' ' if provider else ''}{category.replace('_', ' ')}"
    result = {
        "provider": provider,
        "category": category,
        "status": status if isinstance(status, int) else None,
        "retryable": retryable,
        "message": summary,
    }
    if developer:
        result["detail"] = sanitize_text(exc)
    return result


def safe_error_message(exc, *, provider="", developer=False):
    result = safe_error(exc, provider=provider, developer=developer)
    message = result["message"]
    if result["status"]:
        message += f" (HTTP {result['status']})"
    if developer and result.get("detail"):
        message += f": {result['detail']}"
    return message


def safe_stored_error(exc, *, provider=""):
    """Persist only the provider/category/status summary, never developer detail."""
    return safe_error_message(exc, provider=provider, developer=False)
