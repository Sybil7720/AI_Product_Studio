from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def generate_ads_strategy():

    product = get_product()


    customer = load_product_file(
        "strategy/customer_profile.md"
    )


    differentiation = load_product_file(
        "strategy/differentiation.md"
    )


    video_strategy = load_product_file(
        "video/video_strategy.md"
    )


    result = {}



    result["hooks"] = f"""
# Advertising Hooks


Product:

{product}



## TikTok First 3 Seconds Hooks



Hook 1:

"Your BMW interior looks outdated?"

Scene:

Show original interior.



Hook 2:

"Only 10 seconds to upgrade your BMW."

Scene:

Quick installation.



Hook 3:

"Luxury feeling without expensive modification."

Scene:

Before / After comparison.



Hook 4:

"Small change. Big difference."

Scene:

Close-up carbon fiber texture.



"""


    result["tiktok"] = f"""
# TikTok Ads Creative Strategy



Target Customer:


{customer}



## Creative Structure



0-3 seconds:

Problem trigger.


Show:

Original BMW interior.



3-8 seconds:

Solution.


Show:

Installation process.



8-15 seconds:

Transformation.


Show:

Premium upgraded interior.



CTA:


Upgrade your BMW interior today.


## Creative Style:


- Real car scene
- Fast editing
- Close-up details
- Lifestyle feeling



"""



    result["amazon"] = f"""
# Amazon Ads Strategy



Product:

{product}



## Campaign Direction



Main Keywords:


BMW interior accessories

BMW carbon fiber trim

BMW gear shift cover



Advertising Angle:



1.

Premium appearance upgrade



2.

Easy installation



3.

Affordable customization



## Sponsored Product Strategy:


Focus on:

High conversion keywords.


Test:

- Exact match
- Phrase match
- Long-tail keywords



"""



    result["angles"] = f"""
# Creative Angles



## Angle 1

Before / After Transformation


Message:

Turn ordinary BMW interior into sporty premium style.



## Angle 2

Affordable Luxury


Message:

Small modification.
Big visual upgrade.



## Angle 3

DIY Installation


Message:

Upgrade your car without professional tools.



## Angle 4

Car Owner Identity


Message:

Make your BMW different from others.



"""


    return result



def main():


    print("=" * 60)
    print("Ads Creative Agent V0.1")
    print("=" * 60)



    product = get_product()
    result = generate_ads_strategy()



    save_output(
        f"products/{product}/output/ads/hooks.md",
        result["hooks"]
    )


    save_output(
        f"products/{product}/output/ads/tiktok_ads.md",
        result["tiktok"]
    )


    save_output(
        f"products/{product}/output/ads/amazon_ads.md",
        result["amazon"]
    )


    save_output(
        f"products/{product}/output/ads/creative_angles.md",
        result["angles"]
    )



    print(
        "✅ Ads creative generated"
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
