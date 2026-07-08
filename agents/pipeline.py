import subprocess
import sys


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

    print("""
========================================
AI Product Pipeline V1.0
========================================
""")


    agents = [
        "research_agent",
        "intelligence_agent",
        "image_agent",
        "video_agent"
    ]


    for agent in agents:
        run_agent(agent)


    print("""
========================================
✅ Product package generated
========================================
""")


if __name__ == "__main__":
    main()