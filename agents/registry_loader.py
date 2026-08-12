import json
import os

from pathlib import Path

from .paths import REGISTRY_ROOT


def get_registry_path():

    registry_name = os.getenv(
        "AGENT_REGISTRY",
        "agents.json"
    )


    registry_path = Path(registry_name)
    return registry_path if registry_path.is_absolute() else REGISTRY_ROOT / registry_path





def load_agents():


    registry_path = get_registry_path()


    with open(

        registry_path,

        "r",

        encoding="utf-8"

    ) as f:

        registry = json.load(f)



    agents = []

    orders = {}



    for name, info in registry.items():


        if info.get("status") != "stable":

            continue



        order = info.get(
            "order",
            999
        )


        # 检查 order 冲突

        if order in orders:

            raise ValueError(

                f"""

Agent order conflict:

{orders[order]}

and

{name}

both use order {order}

Please update registry.

"""

            )



        orders[order] = name



        agents.append(

            (
                order,

                name

            )

        )



    agents.sort(

        key=lambda x:x[0]

    )


    return [

        item[1]

        for item in agents

    ]





if __name__ == "__main__":


    agents = load_agents()


    print()

    print(
        "Registered Agents:"
    )


    print(
        f"Total: {len(agents)}"
    )


    print()


    for index, agent in enumerate(
        agents,
        1
    ):

        print(
            f"{index}. {agent}"
        )
