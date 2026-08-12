import os
from ..paths import load_project_dotenv

load_project_dotenv()

def get_provider():

    provider = os.getenv(
        "VISION_PROVIDER",
        "mock"
    )


    print(
        "VISION PROVIDER:",
        provider
    )


    if provider == "mock":

        from .mock_vision import analyze_image

        return analyze_image


    elif provider == "openai":

        from .openai_vision import analyze_image

        return analyze_image

    elif provider == "gemini":

        from .gemini_vision import analyze_image

        return analyze_image

    else:

        raise ValueError(
            f"Unknown vision provider: {provider}"
        )