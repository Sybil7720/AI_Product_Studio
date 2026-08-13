import hashlib
import os
import shutil
import socket
import subprocess
import uuid
from pathlib import Path

import pytest

from agents.paths import DESIGN_ROOT, PRODUCT_ROOT, REPOSITORY_ROOT


TEST_PREFIX = "__canonical_test_"


def _tracked_product_hashes():
    result = subprocess.run(
        ["git", "ls-files", "products"], cwd=REPOSITORY_ROOT,
        text=True, capture_output=True, check=True,
    )
    hashes = {}
    for relative in result.stdout.splitlines():
        path = REPOSITORY_ROOT / relative
        if path.is_file():
            hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


@pytest.fixture(scope="session", autouse=True)
def protect_tracked_products():
    before = _tracked_product_hashes()
    yield
    after = _tracked_product_hashes()
    assert after == before, "canonical tests modified tracked product data"


@pytest.fixture(autouse=True)
def zero_api_environment(monkeypatch):
    for key in (
        "OPENAI_API_KEY", "GEMINI_API_KEY", "REPLICATE_API_TOKEN",
        "SERPAPI_API_KEY", "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY",
        "CLOUDINARY_API_SECRET",
    ):
        # Empty values prevent a user's local .env from being loaded over the
        # zero-key canonical test environment (python-dotenv does not override).
        monkeypatch.setenv(key, "")
    for key, value in {
        "VISION_PROVIDER": "mock", "SEARCH_PROVIDER": "mock",
        "IMAGE_PROVIDER": "mock", "VIDEO_PROVIDER": "mock",
        "VIDEO_GENERATION_PROVIDER": "mock", "LISTING_REWRITE_PROVIDER": "mock",
        "DESIGN_IMAGE_PROVIDER": "mock", "REFERENCE_PROVIDER": "mock",
        "IMAGE_HOSTING_PROVIDER": "mock",
    }.items():
        monkeypatch.setenv(key, value)

    def blocked(*_args, **_kwargs):
        raise AssertionError("external network access is forbidden in canonical tests")

    monkeypatch.setattr(socket, "create_connection", blocked)
    try:
        import requests
        monkeypatch.setattr(requests.sessions.Session, "request", blocked)
    except ImportError:
        pass
    yield


@pytest.fixture
def product_factory():
    created = []

    def create(label="product"):
        name = f"{TEST_PREFIX}{label}_{uuid.uuid4().hex[:10]}"
        root = PRODUCT_ROOT / name
        root.mkdir(parents=True)
        created.append(root)
        return name, root

    yield create
    for root in created:
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture
def template_factory():
    created = []

    def create():
        template_id = f"template_{TEST_PREFIX}{uuid.uuid4().hex[:10]}"
        root = DESIGN_ROOT / "templates" / template_id
        (root / "analysis").mkdir(parents=True)
        created.append(root)
        return template_id, root

    yield create
    for root in created:
        shutil.rmtree(root, ignore_errors=True)


def pytest_sessionfinish(session, exitstatus):
    for path in PRODUCT_ROOT.glob(f"{TEST_PREFIX}*"):
        shutil.rmtree(path, ignore_errors=True)
