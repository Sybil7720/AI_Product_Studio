from pathlib import Path
import requests
import replicate


def generate_video(
    prompt,
    output_path
):

    print(
        "Generating Replicate video..."
    )


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    model = (
        "minimax/video-01"
    )


    result = replicate.run(
        model,
        input={
            "prompt": prompt
        }
    )


    # Compatible with different Replicate outputs
    if isinstance(result, list):

        video_url = result[0]

    else:

        video_url = str(result)


    print(
        "Downloading video..."
    )


    response = requests.get(
        video_url
    )


    if response.status_code != 200:

        raise Exception(
            f"Video download failed: {response.status_code}"
        )


    with open(
        output_path,
        "wb"
    ) as f:

        f.write(
            response.content
        )


    print(
        "Created:",
        output_path
    )


    return output_path