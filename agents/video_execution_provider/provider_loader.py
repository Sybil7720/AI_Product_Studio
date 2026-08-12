import importlib.util
import os

from ..paths import load_project_dotenv


SUPPORTED_PROVIDERS = ("mock", "replicate")


def provider_availability(provider, *, check_runtime=False):
    load_project_dotenv()
    name = str(provider or "").strip().lower()
    if name == "mock":
        return {
            "provider": "mock", "available": True, "status": "available",
            "model": "mock-video-v1", "credential_configured": False,
            "dependency_available": True, "timeout_bounded": True,
        }
    if name == "replicate":
        credential = bool(os.getenv("REPLICATE_API_TOKEN")) if check_runtime else None
        model = os.getenv("VIDEO_GENERATION_MODEL", "").strip()
        dependency = importlib.util.find_spec("replicate") is not None
        return {
            "provider": "replicate",
            "available": False,
            "status": "implementation_complete_but_real_gate_blocked",
            "model": model,
            "credential_configured": credential,
            "dependency_available": dependency,
            "timeout_bounded": False,
            "reason": "The installed Replicate SDK does not expose a proven bounded generation timeout.",
        }
    return {
        "provider": name, "available": False, "status": "unsupported",
        "model": "", "credential_configured": False,
        "dependency_available": False, "timeout_bounded": False,
    }


def get_provider(provider):
    name = str(provider or "").strip().lower()
    if name == "mock":
        from .mock_video import generate_video
        return generate_video
    if name == "replicate":
        from .replicate_video import generate_video
        return generate_video
    raise ValueError(f"Unsupported modern video provider: {name}")
