import json
import os
import subprocess

import pytest

from agents.design_memory_store import SCAFFOLDS, load_memory, memory_paths
from agents.paths import REPOSITORY_ROOT


@pytest.mark.parametrize("name", sorted(SCAFFOLDS))
def test_missing_runtime_initializes_from_immutable_example(tmp_path, name):
    runtime, example = memory_paths(name, tmp_path)
    example.write_text(json.dumps(SCAFFOLDS[name], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    before = example.read_bytes()
    loaded = load_memory(name, tmp_path)
    assert loaded == SCAFFOLDS[name]
    assert json.loads(runtime.read_text(encoding="utf-8")) == SCAFFOLDS[name]
    assert example.read_bytes() == before


def test_existing_runtime_is_preserved_without_merge_or_reset(tmp_path):
    runtime, example = memory_paths("design_feedback", tmp_path)
    example.write_text(json.dumps(SCAFFOLDS["design_feedback"]), encoding="utf-8")
    existing = {"schema_version": "2.0", "feedback": [{"feedback_id": "fixture"}], "custom": "preserved"}
    runtime.write_text(json.dumps(existing), encoding="utf-8")
    before = runtime.read_bytes()
    assert load_memory("design_feedback", tmp_path) == existing
    assert runtime.read_bytes() == before


def test_atomic_initialization_failure_leaves_no_partial_runtime(tmp_path, monkeypatch):
    runtime, example = memory_paths("design_memory", tmp_path)
    example.write_text(json.dumps(SCAFFOLDS["design_memory"]), encoding="utf-8")
    before = example.read_bytes()

    def fail_replace(*_args, **_kwargs):
        raise OSError("synthetic atomic replace failure")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="synthetic atomic replace failure"):
        load_memory("design_memory", tmp_path)
    assert not runtime.exists()
    assert not list(tmp_path.glob("*.tmp"))
    assert example.read_bytes() == before


def test_canonical_runtime_paths_are_ignored_and_examples_are_not():
    runtime_paths = [f"designs/memory/{name}.json" for name in sorted(SCAFFOLDS)]
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", *runtime_paths],
        cwd=REPOSITORY_ROOT, text=True, capture_output=True, check=True,
    )
    assert set(result.stdout.splitlines()) == set(runtime_paths)
    for name in sorted(SCAFFOLDS):
        example = f"designs/memory/{name}.example.json"
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", example],
            cwd=REPOSITORY_ROOT, text=True, capture_output=True,
        )
        assert result.returncode == 1

