import subprocess
import sys


from .registry_loader import load_agents


PRODUCT = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "bmw_gear_shift_cover"
)


agents = load_agents()


print(
    f"Testing {len(agents)} agents..."
)

print(
    f"Product: {PRODUCT}"
)


for agent in agents:

    print("\n" + "="*50)

    print(
        "Testing:",
        agent
    )


    try:

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                f"agents.{agent}",
                PRODUCT
            ],
            timeout=60
        )


        if result.returncode == 0:

            print(
                "✅ OK"
            )

        else:

            print(
                "❌ Failed"
            )


    except Exception as e:

        print(
            "❌ Error:",
            e
        )