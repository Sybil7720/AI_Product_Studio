import os

from dotenv import load_dotenv


load_dotenv()


def get_provider(provider_name=None):
    name = (provider_name or os.getenv("DESIGN_IMAGE_PROVIDER", "mock")).lower()
    if name == "mock":
        from .mock_design_image import create_image

        return name, create_image
    if name == "gemini":
        from .gemini_design_image import create_image

        return name, create_image
    raise ValueError(f"Unknown Design Image Provider: {name}")

