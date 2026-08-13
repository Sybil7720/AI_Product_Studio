"""Lazy, atomic initialization for canonical Design Memory runtime files."""

import json
import os
from pathlib import Path

from .paths import DESIGN_ROOT


SCHEMA_VERSION = "2.0"
MEMORY_ROOT = DESIGN_ROOT / "memory"
SCAFFOLDS = {
    "design_memory": {"schema_version": SCHEMA_VERSION, "templates": []},
    "design_feedback": {"schema_version": SCHEMA_VERSION, "feedback": []},
    "design_preferences": {
        "schema_version": SCHEMA_VERSION,
        "updated_at": "",
        "sample_size": 0,
        "keep_count": 0,
        "reject_count": 0,
        "trend_status": "early_signal",
        "minimum_samples": 3,
        "preferred": {
            "design_modes": [], "templates": [], "image_types": [], "user_tags": [],
        },
        "avoid": {"user_tags": []},
    },
}


def memory_paths(name, root=None):
    if name not in SCAFFOLDS:
        raise ValueError(f"Unknown Design Memory document: {name}")
    base = Path(root) if root is not None else MEMORY_ROOT
    return base / f"{name}.json", base / f"{name}.example.json"


def _read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def load_memory(name, root=None):
    """Read canonical runtime, lazily creating it from the tracked example."""
    runtime_path, example_path = memory_paths(name, root)
    if runtime_path.exists():
        return _read_object(runtime_path)
    scaffold = _read_object(example_path) if example_path.exists() else SCAFFOLDS[name]
    if scaffold.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Unsupported Design Memory schema: {example_path}")
    atomic_write_json(runtime_path, scaffold)
    return _read_object(runtime_path)


def write_memory(name, data, root=None):
    runtime_path, _ = memory_paths(name, root)
    atomic_write_json(runtime_path, data)
    return runtime_path

