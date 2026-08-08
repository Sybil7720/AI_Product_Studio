import os

from dotenv import load_dotenv


load_dotenv()


def get_provider():
    provider = os.getenv("REFERENCE_PROVIDER", "mock").lower()
    if provider == "mock":
        from .mock_reference import search

        return search
    if provider == "serpapi":
        from .serpapi_reference import search

        return search
    raise ValueError(f"Unknown reference provider: {provider}")
