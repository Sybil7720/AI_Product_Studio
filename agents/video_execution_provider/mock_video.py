from pathlib import Path


def generate_video(prompt, output_path, *, timeout_seconds=30):
    del prompt, timeout_seconds
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b"MOCK_OPTIONAL_VIDEO_OUTPUT")
    return {
        "status": "success",
        "provider": "mock",
        "model": "mock-video-v1",
        "output_kind": "mock",
        "output_path": str(output),
        "request_count": 0,
        "download_request_count": 0,
        "retry_count": 0,
        "request_id": "",
        "content_type": "video/mp4",
        "error": "",
    }
