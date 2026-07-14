from pathlib import Path
import json


print("=" * 60)
print("AI Product Studio Validator V1.0")
print("=" * 60)



ROOT = Path(".")



def check_registry():

    print("\nRegistry Check")


    path = (
        ROOT
        / "agents"
        / "registry"
        / "agents.json"
    )


    if not path.exists():

        print(
            "❌ agents.json missing"
        )

        return False


    print(
        "✅ agents.json exists"
    )


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        registry = json.load(f)


    print(
        f"✅ {len(registry)} agents registered"
    )


    return True





def check_agents():

    print("\nAgent Check")


    registry_path = (
        ROOT
        / "agents"
        / "registry"
        / "agents.json"
    )


    with open(
        registry_path,
        "r",
        encoding="utf-8"
    ) as f:

        registry = json.load(f)


    result = True


    for name in registry:

        file = (
            ROOT
            / "agents"
            / f"{name}.py"
        )


        if file.exists():

            print(
                f"✅ {name}.py"
            )

        else:

            print(
                f"❌ Missing {name}.py"
            )

            result = False


    return result





def check_runtime():

    print("\nRuntime Check")


    files = [

        "agents/state_manager.py",

        "agents/runtime_logger.py",

        "runtime/execution.json"

    ]


    result = True


    for f in files:

        if Path(f).exists():

            print(
                f"✅ {f}"
            )

        else:

            print(
                f"❌ {f}"
            )

            result = False


    return result





def check_products():

    print("\nProduct Check")


    product_path = (
        Path("products")
    )


    if product_path.exists():

        print(
            "✅ products directory"
        )

        return True


    print(
        "❌ products missing"
    )

    return False





def main():

    results = [

        check_registry(),

        check_agents(),

        check_runtime(),

        check_products()

    ]


    print("\n")


    if all(results):

        print(
            "System Status:"
        )

        print(
            "READY 🚀"
        )


    else:

        print(
            "System Status:"
        )

        print(
            "NEEDS FIX"
        )





if __name__ == "__main__":

    main()