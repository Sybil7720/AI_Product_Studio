import hashlib
import os
import re
from pathlib import Path


from ..error_utils import safe_stored_error, sanitize_text
from ..paths import load_project_dotenv

load_project_dotenv()


def _product_slug(image_path):
    parts = image_path.resolve().parts
    try:
        product = parts[parts.index("products") + 1]
    except (ValueError, IndexError):
        product = image_path.parent.name
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", product).strip("-").lower()
    return slug or "product"


def _failed(error):
    message = sanitize_text(error) if isinstance(error, str) else safe_stored_error(error, provider="cloudinary")
    return {
        "url": "",
        "provider": "cloudinary",
        "expires_at": "",
        "status": "failed",
        "error": message,
    }


def upload_image(image_path):
    image_path = Path(image_path)
    credentials = {
        "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME"),
        "api_key": os.getenv("CLOUDINARY_API_KEY"),
        "api_secret": os.getenv("CLOUDINARY_API_SECRET"),
    }
    if not image_path.exists() or not image_path.is_file():
        return _failed(f"Image not found: {image_path}")
    if not all(credentials.values()):
        return _failed("Cloudinary credentials missing")

    try:
        import cloudinary
        import cloudinary.uploader
    except ImportError:
        return _failed("Cloudinary SDK is not installed")

    try:
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
        public_id = f"ai_product_studio/references/{_product_slug(image_path)}/{digest}"
        cloudinary.config(**credentials, secure=True)
        response = cloudinary.uploader.upload(
            str(image_path),
            public_id=public_id,
            overwrite=True,
            resource_type="image",
        )
    except Exception as exc:
        return _failed(exc)

    url = response.get("secure_url", "")
    if not isinstance(url, str) or not url.startswith("https://"):
        return _failed("Cloudinary did not return an HTTPS URL")
    return {
        "url": url,
        "provider": "cloudinary",
        "expires_at": "",
        "status": "success",
        "error": "",
    }
