import os

from ..paths import load_project_dotenv

load_project_dotenv()



def get_provider():


    provider = os.getenv(
        "SEARCH_PROVIDER",
        "mock"
    )


    print(
        "SEARCH PROVIDER:",
        provider
    )



    if provider == "mock":


        from .mock_search import search

        return search



    elif provider == "google":


        from .google_search import search

        return search



    else:


        raise ValueError(

            f"Unknown search provider: {provider}"

        )