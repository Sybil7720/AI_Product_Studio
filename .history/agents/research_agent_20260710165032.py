from .utils import (
    load_spec,
    parse_front_matter,
    save_research
)

from .template_engine import (
    load_template,
    render_template
)

from .product_context import get_product


def main():

    print("=" * 60)
    print("Research Agent V0.5")
    print("=" * 60)


    # 当前产品
    product_name = get_product()


    # 读取产品资料
    content = load_spec()


    product, markdown = parse_front_matter(content)


    # 加载模板
    template = load_template(
        "research_template.md"
    )


    # 通用分析字段

    product["product_position"] = (
        f"{product.get('product_name', product_name)} "
        "是一款面向海外市场的汽车改装产品，"
        "提升车辆使用体验和视觉效果"
    )


    product["selling_points"] = (
        "- 高品质材料\n"
        "- 简单安装\n"
        "- 提升外观效果\n"
        "- 实用性升级"
    )


    product["main_image"] = (
        "展示产品安装后的真实使用效果"
    )


    product["scene_image"] = (
        "真实车辆使用场景展示"
    )


    product["detail_image"] = (
        "突出产品材质和工艺细节"
    )


    product["video_plan"] = (
        "0-3秒：展示原始状态\n"
        "3-7秒：展示安装过程\n"
        "7-10秒：展示升级效果"
    )


    product["keywords"] = (
        product.get(
            "product_name",
            product_name
        )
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