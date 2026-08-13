import json
import os
import subprocess
import sys

from agents.paths import (
    DESIGN_ROOT, LOG_ROOT, PRODUCT_ROOT, REGISTRY_ROOT, RELEASE_ROOT,
    REPOSITORY_ROOT, RUNTIME_ROOT, TASK_ROOT,
)


def test_roots_resolve_from_source_location():
    for root in (DESIGN_ROOT, PRODUCT_ROOT, TASK_ROOT, RUNTIME_ROOT, LOG_ROOT, RELEASE_ROOT):
        assert root.is_absolute()
        assert root == REPOSITORY_ROOT / root.name
    assert REGISTRY_ROOT == REPOSITORY_ROOT / "agents" / "registry"


def test_app_import_from_repo_and_non_root_cwd(tmp_path, product_factory):
    product_factory("startup")
    script = "import json, app; from agents.paths import PRODUCT_ROOT; print(json.dumps({'root': str(PRODUCT_ROOT)}))"
    env = {**os.environ, "PYTHONPATH": str(REPOSITORY_ROOT)}
    for cwd in (REPOSITORY_ROOT, tmp_path):
        result = subprocess.run([sys.executable, "-c", script], cwd=cwd, env=env, text=True, capture_output=True, timeout=60)
        assert result.returncode == 0, result.stderr
        payload = json.loads(result.stdout.splitlines()[-1])
        assert payload["root"] == str(PRODUCT_ROOT)
    for name in ("products", "designs", "tasks", "runtime", "logs", "release"):
        assert not (tmp_path / name).exists()
