from .utils import (
    load_spec,
    save_output,
    load_product_file
)


def generate_video(
    product,
    customer_profile,
    differentiation,
    hooks
):

    video = {}


    video["strategy"] = f"""
# Video Strategy


## Target Customer

{customer_profile}


## Differentiation

{differentiation}


## TikTok Hook Reference

{hooks}


## Core Conversion Logic


第一秒：
制造原车内饰普通的痛点。


中间：
展示快速安装，降低购买顾虑。


最后：
展示升级效果，制造购买欲。


"""



    video["storyboard"] = """
# BMW Gear Shift Cover TikTok Storyboard


## 0-3秒

画面：

宝马原车排挡区域。


镜头：

快速推进特写。


字幕：

"Your BMW interior feels ordinary?"

目的：

制造痛点。


---


## 3-7秒


画面：

手部安装碳纤维排挡贴盖。


镜头：

近距离安装。


字幕：

"Easy upgrade in seconds"


目的：

降低安装门槛。


---


## 7-12秒


画面：

完成后的BMW内饰。


镜头：

环绕展示。


字幕：

"Small upgrade.
Big difference."


目的：

强化价值。


"""



    video["ai_prompt"] = """
Create a 12-second premium automotive short video.


Product:

BMW Carbon Fiber Gear Shift Cover.


Style:

Luxury automotive commercial.

TikTok product marketing style.


Scene:

Real BMW interior.

Cinematic lighting.

Close-up macro shots.

Smooth camera movement.


Sequence:


1.
Before installation.
Show ordinary factory interior.


2.
Hands installing carbon fiber cover.


3.
Final upgraded interior.


Mood:

Sporty,
premium,
modern,
realistic.


Camera:

Macro lens.
Slow motion.
4K realistic product video.

"""



    return video



def main():

    print("=" * 60)
    print("Video Agent V0.2")
    print("=" * 60)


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
    "output/video/video_strategy.md",
    video["strategy"]
)

save_output(
        "output/video/storyboard.md",
        video["storyboard"]
    )


save_output(
        "output/video/ai_video_prompt.md",
        video["ai_prompt"]
    )


print("\n✅ Video assets generated")


if __name__ == "__main__":
    main()