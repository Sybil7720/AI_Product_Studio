from .utils import (
    load_spec,
    save_output
)


def generate_video(product):

    video = {}

    video["storyboard"] = """
# 10秒汽车配件展示视频分镜

## 0-2秒
画面：
展示宝马原车排挡区域

镜头：
近距离特写

目的：
展示升级前状态


## 2-6秒
画面：
安装碳纤维排挡贴盖

镜头：
手部安装过程

重点：
突出简单安装


## 6-10秒
画面：
完成后的宝马内饰效果

镜头：
环绕展示

重点：
高级运动感
"""


    video["ai_prompt"] = """
Create a 10-second automotive product video.

Product:
BMW Carbon Fiber Gear Shift Cover.

Style:
Premium automotive commercial.

Scene:
BMW interior.
Professional lighting.
Close-up installation.
Smooth camera movement.

Sequence:
Before installation,
installation process,
final upgraded interior.

Realistic,
high-end,
4K product video.
"""


    return video



def main():

    print("=" * 60)
    print("Video Agent V0.1")
    print("=" * 60)


    product = load_spec(
        "bmw_gear_shift_cover"
    )


    video = generate_video(product)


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