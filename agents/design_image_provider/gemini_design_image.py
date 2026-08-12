import mimetypes
import os
from pathlib import Path


from ..paths import load_project_dotenv

load_project_dotenv()

SUPPORTED_OPERATIONS = {"edit", "generate"}
SUPPORTED_IMAGE_SIZES = {"1K", "2K"}

PRODUCT_ANATOMY_GUARD = """
PRODUCT IMAGE is the single source of truth for product identity and anatomy.
A factual feature is not permission to create a physical object.
Only physical components visibly present in the PRODUCT IMAGE may appear.
Preserve the exact visible component and accessory count.
Never add, remove, duplicate, replace, resize, recolor, or redesign any component,
accessory, connector, cable, filter, nozzle, button, opening, logo, control,
interface, or physical feature.
TEMPLATE controls visual design only. REFERENCES control presentation inspiration only.
TEMPLATE and REFERENCES are never valid sources for product anatomy, components,
accessories, interfaces, or functions.
"USB charging" is a factual selling point. It does not permit adding another USB
cable, connector, charger, or port.
"multiple cleaning nozzles" does not permit inventing, duplicating, or importing
extra nozzles, filters, or accessories.
""".strip()

CONTENT_GUARD = """
TEMPLATE and REFERENCES are visual references only.
Never copy, translate, paraphrase, imitate, or reuse visible text from TEMPLATE or
REFERENCES. Their typography, hierarchy, placement, scale, spacing, and density may
be used as visual inspiration, but their actual words are forbidden.
Only explicitly approved evidence-backed output text may appear.
Never introduce unsupported brand names, model names, product categories, technical
specifications, installation claims, compatibility claims, performance claims, or
marketing phrases. If approved output text is empty, produce the image without
marketing copy.
""".strip()


def _load_gemini_sdk():
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        dependency = getattr(exc, "name", None) or "google-genai"
        raise RuntimeError(
            f"Provider unavailable. Missing dependency: {dependency}. "
            "Install project dependencies or switch to Mock provider."
        ) from None
    return genai, types


def _image_part(path, types):
    path = Path(path)
    mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
        mime_type = "image/jpeg"
    return types.Part.from_bytes(data=path.read_bytes(), mime_type=mime_type)


def _fidelity_instructions(task):
    fidelity = task.get("product_fidelity", {})
    enabled = [
        key for key in (
            "preserve_shape", "preserve_proportions", "preserve_logo",
            "preserve_material", "preserve_color", "preserve_visible_features",
        )
        if fidelity.get(key)
    ]
    forbidden = fidelity.get("forbidden_changes", [])
    return (
        "PRODUCT FIDELITY HAS THE HIGHEST PRIORITY. Preserve: "
        + ", ".join(enabled)
        + ". Forbidden changes: "
        + "; ".join(forbidden)
        + "."
    )


def _approved_output_text(task):
    if task.get("image_type") == "hero":
        return []
    if task.get("image_type") != "feature":
        return []
    approved = []
    for item in task.get("selling_points", []):
        if not isinstance(item, dict) or not item.get("source"):
            continue
        text = str(item.get("text", "")).strip()
        if text and text not in approved:
            approved.append(text)
    return approved


def _parts(operation, task, product_image, template_image, reference_images, types):
    approved_text = _approved_output_text(task)
    approved_instruction = (
        "APPROVED OUTPUT TEXT = " + repr(approved_text) + ". "
        "This is a closed whitelist. Very short layout formatting may preserve the exact "
        "meaning, but must not add numbers, voltage, power, quantities, materials, brands, "
        "models, compatibility, installation instructions, or performance descriptions."
        if approved_text
        else "APPROVED OUTPUT TEXT = []. Render no marketing copy or factual text."
    )
    parts = [
        types.Part.from_text(
            text=(
                PRODUCT_ANATOMY_GUARD
                + "\n\n"
                + CONTENT_GUARD
                + "\n\n"
                + approved_instruction
                + "\n\nROLE: You are a product-faithful ecommerce image editor. "
                "Follow the labeled image roles exactly. "
                + _fidelity_instructions(task)
            )
        ),
        types.Part.from_text(
            text=(
                "PRODUCT IMAGE = the current real product and the authoritative identity source. "
                "Its shape, proportions, logo, buttons, ports, attachments, materials, colors, "
                "and visible features must remain unchanged."
            )
        ),
        _image_part(product_image, types),
    ]
    if template_image:
        parts.extend(
            [
                types.Part.from_text(
                    text=(
                        "TEMPLATE = learn only its design language, layout, hierarchy, colors, "
                        "spacing, typography character, and visual style. Never copy the product "
                        "or any visible words shown in the template."
                    )
                ),
                _image_part(template_image, types),
            ]
        )
    else:
        parts.append(types.Part.from_text(text="TEMPLATE = unavailable; use no template product content."))
    parts.append(
        types.Part.from_text(
            text=(
                "REFERENCES = use only for composition, scene, lighting, and product-presentation "
                "ideas. Never replace the PRODUCT IMAGE with a reference product and never copy "
                "a single reference literally. Never copy, translate, or paraphrase reference "
                "brands, labels, specifications, captions, or marketing text."
            )
        )
    )
    for reference in (reference_images or [])[:3]:
        parts.append(_image_part(reference, types))
    parts.append(
        types.Part.from_text(
            text=(
                f"OPERATION: {operation}. TASK COMPOSITION: {task.get('composition', '')}. "
                f"GENERATION PROMPT: {task.get('generation_prompt', '')}. "
                f"EDIT INSTRUCTIONS: {'; '.join(task.get('edit_instructions', []))}. "
                f"NEGATIVE CONSTRAINTS: {'; '.join(task.get('negative_constraints', []))}. "
                "Treat every selling point as factual copy only, never as permission to add a visible "
                "object. Re-check the PRODUCT IMAGE before returning: its exact visible component and "
                "accessory counts must be unchanged. Re-check every visible word against APPROVED OUTPUT "
                "TEXT and remove anything not on that closed whitelist. Return one final ecommerce image. "
                "Product identity and evidence accuracy override all style references."
            )
        )
    )
    return parts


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
    genai, types = _load_gemini_sdk()
    if operation not in SUPPORTED_OPERATIONS:
        raise ValueError(f"Unsupported operation: {operation}")
    if image_size not in SUPPORTED_IMAGE_SIZES:
        raise ValueError(f"Unsupported image size: {image_size}")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing")
    model = os.getenv("DESIGN_IMAGE_MODEL", "gemini-3.1-flash-image")
    client = genai.Client(api_key=api_key)
    try:
        response = client.models.generate_content(
            model=model,
            contents=types.Content(
                role="user",
                parts=_parts(
                    operation, task, product_image, template_image,
                    reference_images, types,
                ),
            ),
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio=aspect_ratio,
                    image_size=image_size,
                ),
            ),
        )
    finally:
        client.close()
    for part in response.parts or []:
        if part.inline_data and part.inline_data.data:
            return {
                "image_bytes": part.inline_data.data,
                "mime_type": part.inline_data.mime_type or "image/png",
                "provider": "gemini",
                "model": model,
            }
    raise RuntimeError("Gemini returned no image data")
