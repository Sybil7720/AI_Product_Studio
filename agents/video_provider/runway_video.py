from pathlib import Path


def generate_video(
    prompt,
    output_path
):

    print(
        "Runway video provider placeholder"
    )


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    with open(
        output_path,
        "wb"
    ) as f:

        f.write(
            b"RUNWAY_PLACEHOLDER"
        )


    return output_path