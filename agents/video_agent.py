import json

from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product

from .utils import (
    load_spec,
    save_output,
    load_product_file
)



def check_image_quality(product):

    report = (

         PRODUCT_ROOT
         /
         product
         /
         "generated"
         /
         "image_quality_report.json"
    )


    if not report.exists():

        print(
             "❌ Image quality report missing"
        )
        return False


    with open(
         report,
         "r",
         encoding="utf-8"
    ) as f:
         data = json.load(f)



    if data.get("passed"):
        print(
             "✅ Image quality passed"
        )
        return True


    else:

        print(
             "❌ Image quality failed"
        )

        return False



def generate_video(
     product,
     customer_profile,
     differentiation,
     hooks
):


     video = {}



     video["strategy"] = f"""
# Video Strategy

## Product
{product}

## Customer
{customer_profile}


## Differentiation
{differentiation}

## TikTok Hooks
{hooks}


## Conversion Logic


0-3 seconds:
Show original problem.


3-8 seconds:
Show installation.


8-12 seconds:
Show upgraded result.

"""



     video["storyboard"] = """

# BMW Gear Shift Cover TikTok Storyboard


## 0-3s
Scene:
Original BMW interior.


Camera:
Macro close-up.


Hook:

"Your BMW interior feels ordinary?"


---


## 3-8s

Scene:

Installing carbon fiber cover.


Camera:

Hand installation close shot.


Hook:

"Upgrade in seconds"


---


## 8-12s

Scene:

Finished BMW interior.


Camera:

Cinematic movement.


Hook:

"Small upgrade.
Big difference."

"""



     video["ai_prompt"] = """

Create a 12 second premium automotive TikTok video.


Product:

BMW Carbon Fiber Gear Shift Cover


Style:

Luxury automotive commercial.


Scenes:

1.
Before installation.


2.
Installation process.


3.
Final upgraded BMW interior.


Camera:

Macro lens.

Smooth movement.

Cinematic lighting.

4K realistic.


"""



     return video





def main():


    print("=" * 60)

    print(
         "Video Agent V1.0"
    )

    print("=" * 60)



    product_name = get_product()


    if not check_image_quality(
         product_name
    ):

        print(
             "Video generation stopped."
        )

        return



    product = load_spec()


    customer_profile = load_product_file(
         "strategy/customer_profile.md"
    )


    differentiation = load_product_file(
         "strategy/differentiation.md"
    )


    hooks = load_product_file(
         "tiktok/hooks.md"
    )



    video = generate_video(
         product,
         customer_profile,
         differentiation,
         hooks
    )



    save_output(
         f"products/{product_name}/output/video/video_strategy.md",
         video["strategy"]
    )


    save_output(
         f"products/{product_name}/output/video/storyboard.md",
         video["storyboard"]
    )


    save_output(
         f"products/{product_name}/output/video/ai_video_prompt.md",
         video["ai_prompt"]
    )


    print(
         "\n✅ Video assets generated"
    )




if __name__ == "__main__":
     import sys
     if len(sys.argv) > 1:
         set_product(sys.argv[1])
     main()
