from .utils import (
    load_spec,
    save_output
)


def generate_image_prompts(product):

    prompts = {}

    prompts["main_image"] = """
1688电商主图设计：

产品：BMW Gear Shift Cover

要求：
- 白色背景
- 产品主体突出
- 展示碳纤维纹理
- 高端汽车改装风格
- 高清商业摄影
"""


    prompts["detail_image"] = """
产品详情页图片：

展示：
- ABS材质细节
- 碳纤维纹理
- 背胶安装方式
- 产品尺寸
"""


    prompts["scene_image"] = """
汽车使用场景：

BMW内饰环境
真实车辆拍摄
展示安装后的升级效果
高级运动风格
"""


    prompts["international"] = """
International version:

Amazon style product image.
Premium automotive accessory.
Clean background.
Professional studio photography.
"""

    return prompts



def main():

    print("=" * 60)
    print("Image Agent V0.1")
    print("=" * 60)


    product = load_spec(
        "bmw_gear_shift_cover"
    )


    prompts = generate_image_prompts(
        product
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