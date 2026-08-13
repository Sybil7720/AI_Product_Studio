from agents.error_utils import safe_error, safe_stored_error, sanitize_text


def test_safe_error_sanitizes_secrets_paths_queries_and_length():
    secret = "sk-proj-SYNTHETIC_TEST_SECRET"
    raw = f"Authorization: Bearer {secret} api_key={secret} https://example.test/path?token=fake /Users/test/private/file.json " + "x" * 400
    clean = sanitize_text(raw)
    assert secret not in clean
    assert "Bearer" not in clean
    assert "token=fake" not in clean
    assert "/Users/test" not in clean
    assert len(clean) <= 241
    assert "[redacted]" in clean and "[local path]" in clean
    assert "local io" in safe_stored_error(FileNotFoundError("/Users/test/private/file.json"))

    class ProviderFailure(RuntimeError):
        status_code = 503

    detail = safe_error(ProviderFailure(raw), provider="synthetic", developer=True)
    assert detail["provider"] == "synthetic"
    assert detail["category"] == "provider_unavailable"
    assert detail["status"] == 503
    assert detail["retryable"] is True
    assert secret not in detail["detail"] and "/Users/test" not in detail["detail"]

