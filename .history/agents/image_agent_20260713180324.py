from .utils import (
    load_spec,
    save_output,
    load_product_file
)


def generate_image_prompts(
    product,
    differentiation,
    image_analysis
):

    prompts = {}


    prompts["visual_strategy"] = f"""
# Visual Strategy


## Market Reference

{image_analysis}


## Differentiation Strategy

{differentiation}


## Direction

打造BMW轻改装高级视觉。


核心：

- 展示升级前后差异
- 强调驾驶氛围提升
- 突出碳纤维运动感
- 强化真实安装场景

"""


    prompts["main_image"] = """
# Main Image Prompt


Amazon / 1688 电商主图：


产品：
BMW Gear Shift Cover


视觉：

BMW内饰升级效果展示。


要求：

- 产品占画面中心
- 展示碳纤维纹理
- 高级汽车摄影风格
- 强烈质感
- 干净背景
- 商业产品摄影


重点：

让用户第一眼看到：
普通内饰 → 高级运动升级

"""


    prompts["detail_image"] = """
# Detail Image Prompt


详情页拆解图：


展示：

1.
ABS材质微距


2.
碳纤维纹理细节


3.
背胶安装方式


4.
产品尺寸比例


5.
安装步骤


风格：

汽车改装品牌视觉。
"""


    prompts["scene_image"] = """
# Scene Image Prompt


真实BMW驾驶环境。


场景：

驾驶座视角。


展示：

安装后的排挡区域。


要求：

- 真实车辆摄影
- 高级内饰氛围
- 运动驾驶感
- 夜晚氛围灯效果


"""


    prompts["international"] = """
# International Product Image


Amazon global marketplace style.


Premium automotive accessory.


Requirements:

- Professional studio photography
- Luxury car modification style
- Clean composition
- High conversion ecommerce image

"""

    prompts["visual_strategy"] = """
# Image Visual Strategy


## Product Position

Premium automotive interior upgrade product.


## Visual Direction

Style:

Luxury automotive.
Clean.
Sporty.
High-end.


## Main Visual Focus

1. Carbon fiber texture
2. Installation simplicity
3. BMW interior upgrade effect


## Image Sequence

Main image:
Product hero shot.


Detail image:
Material and structure.


Scene image:
Installed vehicle effect.


International image:
Amazon premium style.

"""




def main():

    print("=" * 60)
    print("Image Agent V0.2")
    print("=" * 60)


product = load_spec()


differentiation = load_product_file(
    "strategy/differentiation.md"
)


image_analysis = load_product_file(
    "competitor/image_analysis.md"
)


prompts = generate_image_prompts(
    product,
    differentiation,
    image_analysis
)

save_output(
    "output/images/visual_strategy.md",
    prompts["visual_strategy"]
)
save_output(
        "output/images/main_image_prompt.md",
        prompts["main_image"]
    )


save_output(
        "output/images/detail_image_prompt.md",
        prompts["detail_image"]
    )


save_output(
        "output/images/scene_image_prompt.md",
        prompts["scene_image"]
    )


save_output(
        "output/images/international_prompt.md",
        prompts["international"]
    )


print("\n✅ Image prompts generated")


if __name__ == "__main__":
    main()
    save_output(
    "output/images/visual_strategy.md",
    prompts["visual_strategy"]
)