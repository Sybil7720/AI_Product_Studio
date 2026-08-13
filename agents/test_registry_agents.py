import subprocess
import sys

from .registry_loader import load_agents


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 1 or arguments[0].startswith("-"):
        print("Usage: python -m agents.test_registry_agents product_name")
        return 2

    product = arguments[0]
    agents = load_agents()
    print(f"Testing {len(agents)} agents...")
    print(f"Product: {product}")

    for agent in agents:
        print("\n" + "=" * 50)
        print("Testing:", agent)
        try:
            result = subprocess.run(
                [sys.executable, "-m", f"agents.{agent}", product],
                timeout=60,
            )
            print("✅ OK" if result.returncode == 0 else "❌ Failed")
        except Exception as exc:
            print("❌ Error:", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
