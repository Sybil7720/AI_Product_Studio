import sys
from .product_context import set_product
import subprocess
import sys
from .pipeline_config import PIPELINE
from .registry_loader import load_agents

def run_agent(name):

    print("\n" + "=" * 60)
    print(f"Running {name}")
    print("=" * 60)


    subprocess.run(
        [
            sys.executable,
            "-m",
            f"agents.{name}"
        ]
    )



def main():

    DEFAULT_PRODUCT = "bmw_gear_shift_cover"


    if len(sys.argv) > 1:

        product = sys.argv[1]

    else:

        product = DEFAULT_PRODUCT


    set_product(product)


    print(
        f"\nCurrent product: {product}"
    )


    print("""
========================================
AI Product Pipeline V1.0
========================================
""")


    agents = load_agents()


    for agent in agents:

        run_agent(agent)


    print("""
========================================
✅ Product package generated
========================================
""")
    
if __name__ == "__main__":
    main()