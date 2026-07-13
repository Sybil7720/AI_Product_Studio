from pathlib import Path
from .utils import (
    load_spec,
    save_output,
    load_product_file
)
import json

def analyze_product(product):

    result = {}

    result["customer_problem"] = (
        "车主希望提升原车内饰质感，"
        "同时保护原车部件"
    )


    result["buyer_angle"] = (
        "低成本实现高级内饰升级"
    )


    result["selling_points"] = [
        "碳纤维纹理提升运动感",
        "ABS材质轻量耐用",
        "背胶安装无需工具",
        "适配宝马车型"
    ]


    result["1688_title"] = (
        "宝马3系排挡贴盖碳纤维纹理"
        "汽车内饰改装装饰配件"
    )


    result["amazon_title"] = (
        "Carbon Fiber Gear Shift Cover "
        "Trim For BMW Interior"
    )


    result["video_script"] = [
        "0-3秒 展示原车排挡区域",
        "3-7秒 快速安装产品",
        "7-10秒 展示升级后的效果"
    ]


    return result



def main():

    print("=" * 60)
    print("Product Intelligence Agent V0.3")
    print("=" * 60)


product = load_spec()


research = load_product_file(
    "research.md"
)


score = load_product_file(
    "score.md"
)


competitor = load_product_file(
    "competitor/report.md"
)


image_analysis = load_product_file(
    "competitor/image_analysis.md"
)


result = analyze_product(product)
save_output(
    "output/strategy/positioning.md",
    f"""
# Product Positioning


## Research Reference

{research}


## Positioning

低成本BMW内饰升级方案。


核心价值：

- 提升驾驶座舱视觉质感
- 满足年轻车主个性化需求
- 用小成本完成明显升级


"""
)



save_output(
    "output/strategy/differentiation.md",
    f"""
# Product Differentiation


## Competitor Analysis

{competitor}


## Image Opportunity

{image_analysis}


## Strategy


避免只强调：

- ABS材质
- 碳纤维纹理


强化：

- 改装前后变化
- 驾驶氛围提升
- BMW车主身份认同


"""
)



save_output(
    "output/strategy/customer_profile.md",
    f"""
# Customer Profile


## Product Score

{score}


Target Customers:


1. BMW年轻车主

2. 喜欢轻改装用户

3. 注重内饰细节用户

4. 不希望大改车辆的人群


"""
)



save_output(
    "output/tiktok/hooks.md",
    """
# TikTok Hooks


## Hook 1

Your BMW interior looks boring?


## Hook 2

A small upgrade,
a completely different driving feeling.


## Hook 3

BMW owners know this little detail matters.

"""
)
    # 输出1688内容

save_output(
        "output/1688/selling_points.md",
        "\n".join(result["selling_points"])
    )


save_output(
        "output/1688/title.md",
        result["1688_title"]
    )


    # 输出Amazon

save_output(
        "output/amazon/listing.md",
        result["amazon_title"]
    )


    # 输出视频脚本

save_output(
        "output/video/script.md",
        "\n".join(result["video_script"])
    )


print("\n✅ Product content generated")



if __name__ == "__main__":
    main()
