from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def generate_xhs_content():


    product = get_product()


    brain = load_product_file(
        "brain/product_memory.json"
    )


    result = {}


    result["title"] = """

宝马内饰升级｜一个小改装让驾驶氛围感提升很多✨


"""


    result["note"] = f"""

# 宝马内饰小改造分享


最近发现一个很有意思的小升级：

不用拆车，
不用去改装店，

一个小配件就能改变车内视觉效果。


🚗 产品：

{product}


升级前：

原车内饰比较普通，
缺少运动感。


升级后：

碳纤维纹理增加高级感，
驾驶舱氛围明显提升。


安装：

✔ 自带背胶
✔ 几分钟完成
✔ 新手也可以操作


对于喜欢折腾自己爱车的人来说，

这种低成本的小升级真的很有满足感。


"""


    result["hashtags"] = """

#宝马改装
#汽车内饰
#汽车好物
#改装分享
#爱车升级
#驾驶仪式感
#车内氛围感


"""


    result["comments"] = """

评论互动方向：

Q:
这个自己安装会不会很难？


A:
不会，基本就是贴合安装。


Q:
会不会影响原车？


A:
属于轻改装，不破坏原车结构。


Q:
适合哪些车型？

A:
根据车型适配选择即可。


"""


    return result



def main():

    print("=" * 60)
    print("Xiaohongshu Agent V0.1")
    print("=" * 60)


    product = get_product()
    content = generate_xhs_content()


    save_output(
        f"products/{product}/output/platform/xiaohongshu/title.md",
        content["title"]
    )


    save_output(
        f"products/{product}/output/platform/xiaohongshu/note.md",
        content["note"]
    )


    save_output(
        f"products/{product}/output/platform/xiaohongshu/hashtags.md",
        content["hashtags"]
    )


    save_output(
        f"products/{product}/output/platform/xiaohongshu/comments.md",
        content["comments"]
    )


    print(
        "✅ Xiaohongshu content generated"
    )


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
