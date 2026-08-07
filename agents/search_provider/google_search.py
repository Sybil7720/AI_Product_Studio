import os


def search(keyword):

    print(
        "Google Search Provider:",
        keyword
    )


    # V1 placeholder
    # 后续接 Google Custom Search API / SerpAPI


    return [

        {
            "title":
            f"{keyword} product result",

            "platform":
            "Google",

            "keyword":
            keyword,

            "price":
            "unknown",

            "brand":
            "unknown",

            "url":
            ""

        }

    ]