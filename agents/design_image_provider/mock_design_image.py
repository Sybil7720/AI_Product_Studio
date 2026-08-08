import base64


MOCK_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUB"
    "AScY42YAAAAASUVORK5CYII="
)


def create_image(
    *,
    operation,
    task,
    product_image,
    template_image=None,
    reference_images=None,
    image_size="1K",
    aspect_ratio="1:1",
):
    if operation not in {"edit", "generate"}:
        raise ValueError(f"Unsupported operation: {operation}")
    return {
        "image_bytes": MOCK_PNG,
        "mime_type": "image/png",
        "provider": "mock",
        "model": "mock-design-image-v1",
    }

