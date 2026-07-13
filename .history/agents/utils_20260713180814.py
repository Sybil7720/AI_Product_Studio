from pathlib import Path
import yaml


def get_project_root():
    return Path(__file__).resolve().parent.parent


def load_spec(product_name=None):

    from .product_context import get_product

    if product_name is None:
        product_name = get_product()

    product_path = Path(
        f"products/{product_name}/spec.md"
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

    parts = content.split("---", 2)

    yaml_text = parts[1]

    markdown = parts[2]

    data = yaml.safe_load(yaml_text)

    return data, markdown

def save_research(product_name, content):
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

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    return output_path

def save_output(path, content):
    

    from pathlib import Path

    file_path = Path(path)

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

    return str(file_path)


def load_product_file(filename):

    from .product_context import get_product

    product_name = get_product()

    path = (
        Path("products")
        / product_name
        / filename
    )

    if path.exists():

        return path.read_text(
            encoding="utf-8"
        )

    return ""

def load_product_file(relative_path):

    from .product_context import get_product

    product_name = get_product()

    file_path = (
        Path("products")
        / product_name
        / relative_path
    )

    if not file_path.exists():
        return ""

    return file_path.read_text(
        encoding="utf-8"
    )