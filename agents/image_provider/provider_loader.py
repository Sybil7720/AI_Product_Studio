import os

from ..paths import load_project_dotenv

load_project_dotenv()


def get_provider():

    provider = os.getenv(
        "IMAGE_PROVIDER",
        "mock"
    )


    print(
        "IMAGE PROVIDER:",
        provider
    )


    if provider == "mock":

        from .mock_image import generate_image

        return generate_image


    elif provider == "replicate":

        from .replicate_image import generate_image

        return generate_image


    elif provider == "openai":

        from .openai_image import generate_image

        return generate_image


    else:

        raise ValueError(
            f"Unknown image provider: {provider}"
        )