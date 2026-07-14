import sys
from .product_context import set_product
import subprocess
import sys
from .pipeline_config import PIPELINE
from .registry_loader import load_agents

from .runtime_logger import (
    agent_start,
    agent_success,
    agent_failed
)

from .state_manager import (
    init_state,
    update_agent,
    finish_state
)

def run_agent(name):

    print("\n" + "=" * 60)
    print(f"Running {name}")
    print("=" * 60)


    agent_start(name)
    update_agent(
        name,
        "running"
    )

    try:

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                f"agents.{name}"
            ],
            check=True
        )


        agent_success(name)

        update_agent(
            name,
            "success"
        )


    except Exception as e:


        agent_failed(
            name,
            str(e)
        )
        update_agent(
            name,
            "failed"
        )

        print(
            f"❌ Agent failed: {name}"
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

    init_state(
    product,
    agents
)


    for agent in agents:

        run_agent(agent)


    finish_state()


    print("""
========================================
✅ Product package generated
========================================
""")
    
if __name__ == "__main__":
    main()