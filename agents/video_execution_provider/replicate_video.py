"""Safety adapter for Replicate video generation; real execution remains gated."""

import ipaddress
import os
import socket
from pathlib import Path
from urllib.parse import urlsplit

import requests

from ..error_utils import safe_stored_error


ALLOWED_MEDIA_TYPES = {"video/mp4", "video/webm", "application/octet-stream"}


class VideoProviderUnavailable(RuntimeError):
    category = "feature_unavailable"


def _safe_https_url(value, *, resolve_host=True):
    parsed = urlsplit(str(value or ""))
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Provider output must be a public HTTPS URL")
    host = parsed.hostname.casefold()
    if host == "localhost" or host.endswith(".localhost"):
        raise ValueError("Provider output host is not public")
    addresses = []
    try:
        addresses.append(ipaddress.ip_address(host))
    except ValueError:
        if resolve_host:
            try:
                addresses.extend(
                    ipaddress.ip_address(item[4][0])
                    for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
                )
            except OSError as exc:
                raise ValueError("Provider output host could not be validated") from exc
    if any(not address.is_global for address in addresses):
        raise ValueError("Provider output host is not public")
    return str(value)


def _first_url(result):
    value = result[0] if isinstance(result, (list, tuple)) and result else result
    if hasattr(value, "url"):
        value = value.url
    value = str(value or "").strip()
    if not value:
        raise ValueError("Provider returned an empty output")
    return value


def generate_video(
    prompt, output_path, *, timeout_seconds=120, runner=None,
    downloader=None, model=None, resolve_host=True,
):
    output = Path(output_path)
    selected_model = str(model or os.getenv("VIDEO_GENERATION_MODEL", "")).strip()
    if not selected_model:
        raise VideoProviderUnavailable("VIDEO_GENERATION_MODEL is not configured")
    if runner is None:
        if not os.getenv("REPLICATE_API_TOKEN"):
            raise VideoProviderUnavailable("Replicate credential is unavailable")
        try:
            import replicate  # noqa: F401
        except ImportError as exc:
            raise VideoProviderUnavailable("Replicate dependency is unavailable") from exc
        raise VideoProviderUnavailable(
            "Real gate blocked because the installed SDK has no proven bounded generation timeout"
        )

    temporary = output.with_suffix(output.suffix + ".part")
    temporary.unlink(missing_ok=True)
    request_count = 0
    download_request_count = 0
    try:
        request_count = 1
        result = runner(selected_model, input={"prompt": prompt})
        remote_url = _safe_https_url(_first_url(result), resolve_host=resolve_host)
        download_request_count = 1
        response = (downloader or requests.get)(remote_url, timeout=timeout_seconds)
        response.raise_for_status()
        content_type = str(response.headers.get("content-type", "")).split(";", 1)[0].lower()
        if content_type not in ALLOWED_MEDIA_TYPES:
            raise ValueError("Provider download did not return an allowed video media type")
        if not response.content:
            raise ValueError("Provider download returned an empty file")
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_bytes(response.content)
        temporary.replace(output)
        return {
            "status": "success", "provider": "replicate", "model": selected_model,
            "output_kind": "real", "output_path": str(output), "request_count": request_count,
            "download_request_count": download_request_count, "retry_count": 0,
            "request_id": str(getattr(result, "id", "") or ""),
            "content_type": content_type, "error": "",
        }
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        return {
            "status": "failed", "provider": "replicate", "model": selected_model,
            "output_kind": "real", "output_path": "", "request_count": request_count,
            "download_request_count": download_request_count, "retry_count": 0, "request_id": "",
            "content_type": "", "error": safe_stored_error(exc, provider="replicate"),
        }
