from pathlib import Path
import yaml

from .paths import PRODUCT_ROOT, REPOSITORY_ROOT, resolve_repository_path


def get_project_root():
    return REPOSITORY_ROOT



def load_spec(product_name=None):

    from .product_context import get_product


    if product_name is None:
        product_name = get_product()


    product_path = (
        PRODUCT_ROOT
        / product_name
        / "spec.md"
    )


    if not product_path.exists():

        raise FileNotFoundError(
            f"Product spec not found: {product_path}"
        )


    return product_path.read_text(
        encoding="utf-8"
    )



def parse_front_matter(content: str):

    """
    解析 Markdown YAML Front Matter
    """


    if not content.startswith("---"):

        return {}, content


    parts = content.split(
        "---",
        2
    )


    yaml_text = parts[1]

    markdown = parts[2]


    data = yaml.safe_load(
        yaml_text
    )


    return data, markdown



def save_research(
    product_name,
    content
):

    """
    保存 research.md
    """


    project_root = get_project_root()


    output_path = (
        project_root
        / "products"
        / product_name
        / "research.md"
    )


    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(content)


    return output_path



def save_output(
    path,
    content
):

    stored_path = Path(path)
    file_path = resolve_repository_path(stored_path)


    file_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    with open(
        file_path,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(content)


    return str(stored_path) if not stored_path.is_absolute() else str(file_path)



def load_product_file(relative_path):

    from .product_context import get_product

    product = get_product()

    file_path = (
        PRODUCT_ROOT
        / product
        / relative_path
    )


    if not file_path.exists():

        return ""


    return file_path.read_text(
        encoding="utf-8"
    )
