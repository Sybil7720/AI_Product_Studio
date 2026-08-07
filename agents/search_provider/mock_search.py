def search(
    keyword,
    platform=None
):


    print(
        "Mock searching:",
        keyword
    )


    return [

        {

            "title":
            "Carbon Fiber Gear Shift Knob Cover",

            "platform":
            platform or "Google",

            "price":
            "$19.99",

            "brand":
            "Generic",

            "rating":
            "4.6",

            "reviews":
            "328",

            "url":
            "https://example.com"

        },

        {

            "title":
            "BMW Interior Carbon Fiber Shift Trim",

            "platform":
            platform or "Google",

            "price":
            "$29.99",

            "brand":
            "Aftermarket",

            "rating":
            "4.5",

            "reviews":
            "156"

        }

    ]