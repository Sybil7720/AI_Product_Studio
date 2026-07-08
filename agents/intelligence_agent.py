from pathlib import Path
from .utils import load_spec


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
    print("Product Intelligence Agent V0.1")
    print("=" * 60)


    product = load_spec(
        "bmw_gear_shift_cover"
    )


    result = analyze_product(product)


    for key,value in result.items():

        print("\n##", key)

        print(value)



if __name__ == "__main__":
    main()
    