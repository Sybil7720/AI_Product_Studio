import os
from pathlib import Path


def upload_image(image_path):
    image_path = Path(image_path)
    credentials = {
        "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME"),
        "api_key": os.getenv("CLOUDINARY_API_KEY"),
        "api_secret": os.getenv("CLOUDINARY_API_SECRET"),
    }
    if not image_path.exists() or not image_path.is_file():
        return {
            "url": "",
            "provider": "cloudinary",
            "expires_at": "",
            "status": "failed",
        }
    if not all(credentials.values()):
        return {
            "url": "",
            "provider": "cloudinary",
            "expires_at": "",
            "status": "failed",
        }

    try:
        import cloudinary
        import cloudinary.uploader
    except ImportError:
        return {
            "url": "",
            "provider": "cloudinary",
            "expires_at": "",
            "status": "failed",
        }

    try:
        cloudinary.config(**credentials, secure=True)
        response = cloudinary.uploader.upload(
            str(image_path),
            folder="ai_product_studio/references",
            resource_type="image",
        )
    except Exception:
        return {
            "url": "",
            "provider": "cloudinary",
            "expires_at": "",
            "status": "failed",
        }

    url = response.get("secure_url", "")
    return {
        "url": url,
        "provider": "cloudinary",
        "expires_at": "",
        "status": "success" if url else "failed",
    }
