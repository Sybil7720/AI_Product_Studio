from pathlib import Path


def load_spec():
    """
    读取产品 spec.md
    """

    project_root = Path(__file__).resolve().parent.parent

    spec_path = (
        project_root
        / "products"
        / "bmw_gear_shift_cover"
        / "spec.md"
    )

    if not spec_path.exists():
        print("❌ 找不到 spec.md")
        return None

    with open(spec_path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    print("=" * 60)
    print("Research Agent V0.1")
    print("=" * 60)

    spec = load_spec()

    if spec:
        print(spec)


if __name__ == "__main__":
    main()