"""Canonical repository paths derived from source location, never process CWD."""

from pathlib import Path


SOURCE_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = SOURCE_ROOT.parent
PRODUCT_ROOT = REPOSITORY_ROOT / "products"
DESIGN_ROOT = REPOSITORY_ROOT / "designs"
TASK_ROOT = REPOSITORY_ROOT / "tasks"
RUNTIME_ROOT = REPOSITORY_ROOT / "runtime"
LOG_ROOT = REPOSITORY_ROOT / "logs"
RELEASE_ROOT = REPOSITORY_ROOT / "release"
AGENT_ROOT = SOURCE_ROOT
REGISTRY_ROOT = AGENT_ROOT / "registry"
ENV_PATH = REPOSITORY_ROOT / ".env"


def load_project_dotenv():
    """Load the repository .env without depending on the caller's CWD."""
    from dotenv import load_dotenv

    return load_dotenv(dotenv_path=ENV_PATH)


def resolve_repository_path(path):
    """Resolve a stored project-relative path without changing its stored form."""
    value = Path(path)
    return value.resolve() if value.is_absolute() else (REPOSITORY_ROOT / value).resolve()


def repository_relative(path):
    """Return the canonical POSIX project-relative representation when possible."""
    resolved = resolve_repository_path(path)
    try:
        return resolved.relative_to(REPOSITORY_ROOT).as_posix()
    except ValueError:
        return str(resolved)
