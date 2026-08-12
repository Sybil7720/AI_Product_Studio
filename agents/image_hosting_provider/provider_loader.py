import os


from ..paths import load_project_dotenv

load_project_dotenv()


def get_provider():
    provider = os.getenv("IMAGE_HOSTING_PROVIDER", "mock").lower()
    if provider == "mock":
        from .mock_hosting import upload_image

        return upload_image
    if provider == "cloudinary":
        from .cloudinary_hosting import upload_image

        return upload_image
    raise ValueError(f"Unknown image hosting provider: {provider}")
