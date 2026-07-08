from pathlib import Path
from .utils import (
    load_spec,
    save_output
)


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
    print("Product Intelligence Agent V0.2")
    print("=" * 60)


    product = load_spec(
        "bmw_gear_shift_cover"
    )


    result = analyze_product(product)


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
