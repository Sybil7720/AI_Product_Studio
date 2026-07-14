import json
from pathlib import Path


REGISTRY_PATH = (
    Path("agents")
    / "registry"
    / "agents.json"
)



def load_agents():

    with open(
        REGISTRY_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        registry = json.load(f)


    agents = []


    for name, info in registry.items():

        if info.get("status") == "stable":

            agents.append(
                (
                    info.get("order", 999),
                    name
                )
            )


    agents.sort(
        key=lambda x: x[0]
    )


    return [
        agent[1]
        for agent in agents
    ]



if __name__ == "__main__":

    agents = load_agents()


    print(
        "Registered Agents:"
    )


    for agent in agents:

        print(
            "-",
            agent
        )