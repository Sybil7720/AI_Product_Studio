import hashlib
from pathlib import Path


def upload_image(image_path):
    image_path = Path(image_path)
    if not image_path.exists() or not image_path.is_file():
        return {
            "url": "",
            "provider": "mock",
            "expires_at": "",
            "status": "failed",
        }
    digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
    return {
        "url": f"mock://image/{digest}",
        "provider": "mock",
        "expires_at": "",
        "status": "success",
    }
