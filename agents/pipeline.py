import sys
import subprocess
import time


from .product_context import set_product
from .registry_loader import load_agents

from .state_manager import (
    init_state,
    update_agent_status,
    finish_state
)

from .runtime_logger import (
    log_start,
    log_success,
    log_error
)

from .metrics_manager import (
    update_agent_time
)



def run_agent(agent, product):

    print("\n")
    print("=" * 60)
    print(f"Running {agent}")
    print("=" * 60)


    start = time.time()


    log_start(agent)


    update_agent_status(
        agent,
        "running"
    )


    try:

        subprocess.run(
            [
                sys.executable,
                "-m",
                f"agents.{agent}",
                product
            ],
            check=True
        )


        duration = round(
            time.time() - start,
            2
        )


        update_agent_time(
            agent,
            duration
        )


        update_agent_status(
            agent,
            "success"
        )


        log_success(
            agent,
            duration
        )


    except Exception as e:


        duration = round(
            time.time() - start,
            2
        )


        update_agent_status(
            agent,
            "failed"
        )


        log_error(
            agent,
            str(e)
        )


        raise e





def main():


    if len(sys.argv) < 2:

        print(
            "Usage: python -m agents.pipeline product_name"
        )

        return



    product = sys.argv[1]


    set_product(product)


    print(
        f"\nCurrent product: {product}"
    )



    print("""
========================================
AI Product Pipeline V1.5
========================================
""")


    agents = load_agents()



    init_state(
        product,
        agents
    )



    for agent in agents:

        run_agent(
            agent,
            product
        )



    finish_state()



    print("""
========================================
✅ Product package generated
========================================
""")



if __name__ == "__main__":

    main()