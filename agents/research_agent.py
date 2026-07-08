from .utils import (
    load_spec,
    parse_front_matter,
    save_research
)

from .template_engine import (
    load_template,
    render_template
)

def main():

    print("=" * 60)
    print("Research Agent V0.4")
    print("=" * 60)


    product_name = "bmw_gear_shift_cover"


    # 读取产品资料
    content = load_spec(product_name)

    product, markdown = parse_front_matter(content)


    # 加载模板
    template = load_template(
        "research_template.md"
    )


    # 增加分析字段

    product["product_position"] = (
        "宝马车型内饰升级改装产品，"
        "面向追求个性化和驾驶体验提升的车主"
    )


    product["selling_points"] = (
        "- ABS材质\n"
        "- 碳纤维纹理\n"
        "- 易安装\n"
        "- 防刮耐磨"
    )


    product["main_image"] = (
        "展示安装后的宝马内饰效果"
    )


    product["scene_image"] = (
        "真实车辆内饰使用场景"
    )


    product["detail_image"] = (
        "突出碳纤维纹理和产品细节"
    )


    product["video_plan"] = (
        "0-3秒：展示原车\n"
        "3-7秒：安装过程\n"
        "7-10秒：升级效果"
    )


    product["keywords"] = (
        "BMW, Gear Shift, Carbon Fiber, Interior"
    )


    # 生成报告

    report = render_template(
        template,
        product
    )


    path = save_research(
        product_name,
        report
    )


    print("✅ Template rendered:")
    print(path)


if __name__ == "__main__":
    main()