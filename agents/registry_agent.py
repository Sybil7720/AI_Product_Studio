import json
from pathlib import Path

from .utils import save_output



REGISTRY_PATH = (
    Path("agents")
    / "registry"
    / "agents.json"
)



def load_registry():

    if not REGISTRY_PATH.exists():

        raise FileNotFoundError(
            "Agent registry not found"
        )


    with open(
        REGISTRY_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



def generate_report(registry):


    total = len(registry)


    stable = [
        name
        for name, data in registry.items()
        if data.get("status") == "stable"
    ]


    content = f"""
# AI Product Studio Agent Registry Report


## Overview


Total Agents:

{total}


Stable Agents:

{len(stable)}



---


## Agent List


"""


    for name, data in registry.items():

        content += f"""
## {name}


Version:

{data.get("version")}


Purpose:

{data.get("purpose")}


Status:

{data.get("status")}


Input:

{", ".join(data.get("input", []))}


Output:

{", ".join(data.get("output", []))}



---

"""


    return content



def main():

    print("=" * 60)
    print("Agent Registry Agent V0.1")
    print("=" * 60)


    registry = load_registry()


    report = generate_report(
        registry
    )


    save_output(
        "output/system/agent_registry_report.md",
        report
    )


    print(
        "✅ Agent registry report generated"
    )


    print(
        "output/system/agent_registry_report.md"
    )



if __name__ == "__main__":
    main()