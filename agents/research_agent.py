from utils import load_spec, parse_front_matter


def main():

    print("=" * 60)
    print("Research Agent V0.2")
    print("=" * 60)

    content = load_spec("bmw_gear_shift_cover")

    product, markdown = parse_front_matter(content)

    print(product)

    print()

    print(markdown)


if __name__ == "__main__":
    main()
