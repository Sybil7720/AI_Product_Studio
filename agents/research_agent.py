from utils import (
    load_spec,
    parse_front_matter,
    save_research
)


def generate_report(product):

    report = f"""
# {product['product_name']} 产品研究报告


## 1. 产品定位

宝马车型内饰升级装饰产品，
面向汽车改装用户。


## 2. 产品核心卖点

- {product['material']}材质
- 碳纤维纹理
- 易安装
- 防刮耐磨


## 3. 产品参数

- 材质：{product['material']}
- 重量：{product['weight']}
- 颜色：{product['color']}
- 安装方式：{product['installation']}


## 4. 目标市场

平台：

{product['platform']}


## 5. 图片制作建议

主图：
突出产品安装效果。


场景图：
展示宝马车内环境。


细节图：
突出碳纤维纹理。


## 6. 视频制作建议

10秒短视频：

0-3秒：
展示原车状态

3-7秒：
安装过程

7-10秒：
展示升级效果


## 7. SEO关键词

BMW
Gear Shift
Carbon Fiber
Interior
ABS

"""

    return report


def main():

    print("=" * 60)
    print("Research Agent V0.3")
    print("=" * 60)

    product_name = "bmw_gear_shift_cover"

    content = load_spec(product_name)

    product, markdown = parse_front_matter(content)


    report = generate_report(product)


    path = save_research(
        product_name,
        report
    )


    print("✅ Research generated:")
    print(path)


if __name__ == "__main__":
    main()