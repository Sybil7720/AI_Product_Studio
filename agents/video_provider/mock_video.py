from pathlib import Path



def generate_video(
    prompt,
    output_path
):


    print(
        "Generating Mock Video..."
    )


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    # 临时生成模拟视频文件

    with open(
        output_path,
        "wb"
    ) as f:

        f.write(
            b"MOCK_VIDEO_DATA"
        )


    print(
        "Created:",
        output_path
    )


    return output_path