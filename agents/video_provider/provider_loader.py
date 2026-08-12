import os

from ..paths import load_project_dotenv

load_project_dotenv()


def get_provider():

    provider = os.getenv(
        "VIDEO_PROVIDER",
        "mock"
    )


    print(
        "VIDEO PROVIDER:",
        provider
    )


    if provider == "mock":

        from .mock_video import generate_video

        return generate_video



    elif provider == "replicate":

        from .replicate_video import generate_video

        return generate_video



    elif provider == "kling":

        from .kling_video import generate_video

        return generate_video



    elif provider == "runway":

        from .runway_video import generate_video

        return generate_video



    else:

        raise ValueError(
            f"Unknown video provider: {provider}"
        )