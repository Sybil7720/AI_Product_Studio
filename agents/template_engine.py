from pathlib import Path


def get_project_root():
    return Path(__file__).resolve().parent.parent


def load_template(template_name):
    """
    读取模板文件
    """

    project_root = get_project_root()

    template_path = (
        project_root
        / "templates"
        / "research"
        / template_name
    )

    with open(template_path, "r", encoding="utf-8") as f:
        return f.read()


def render_template(template, data):
    """
    替换模板变量
    """

    for key, value in data.items():

        placeholder = "{{" + key + "}}"

        template = template.replace(
            placeholder,
            str(value)
        )

    return template