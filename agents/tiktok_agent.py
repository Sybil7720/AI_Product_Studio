from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def generate_tiktok_content():


    product = get_product()


    brain = load_product_file(
        "brain/product_memory.json"
    )


    result = {}


    result["hooks"] = """

# TikTok Hook Ideas


Hook 1:

I upgraded my BMW interior with this $20 accessory.


Hook 2:

Your BMW interior looks expensive,
but this small upgrade changes everything.


Hook 3:

Before you spend thousands on modifications,
try this first.


Hook 4:

The easiest BMW interior upgrade you can install yourself.


"""


    result["script"] = """

# TikTok Video Script


## 0-3 Seconds

Scene:
Show original BMW interior.

Text:
"Your BMW interior looks outdated?"


## 3-8 Seconds

Scene:
Install carbon fiber gear shift cover.

Action:
Close-up installation shots.


## 8-15 Seconds

Scene:
Show upgraded interior.

Text:
"Small change. Big difference."


## 15-20 Seconds

Scene:
Driving shot.

CTA:

Upgrade your BMW interior today.

"""


    result["caption"] = """

Small upgrade.
Premium feeling.

BMW interior transformation.

#BMW
#CarModification
#CarAccessories

"""


    result["hashtags"] = """

#BMW
#BMWInterior
#CarMods
#CarAccessories
#AutoUpgrade
#JDMStyle
#LuxuryCars

"""


    return result



def main():

    print("=" * 60)
    print("TikTok Agent V0.1")
    print("=" * 60)


    product = get_product()
    content = generate_tiktok_content()


    save_output(
        f"products/{product}/output/platform/tiktok/hooks.md",
        content["hooks"]
    )


    save_output(
        f"products/{product}/output/platform/tiktok/script.md",
        content["script"]
    )


    save_output(
        f"products/{product}/output/platform/tiktok/caption.md",
        content["caption"]
    )


    save_output(
        f"products/{product}/output/platform/tiktok/hashtags.md",
        content["hashtags"]
    )


    print(
        "✅ TikTok content generated"
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
