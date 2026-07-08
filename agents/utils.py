from pathlib import Path
import yaml


def get_project_root():
    return Path(__file__).resolve().parent.parent


def load_spec(product_name: str):
    """
    读取 spec.md
    """

    project_root = get_project_root()

    spec_path = (
        project_root
        / "products"
        / product_name
        / "spec.md"
    )

    with open(spec_path, "r", encoding="utf-8") as f:
        content = f.read()

    return content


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