import hashlib
import json
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


SCHEMA_VERSION = "2.0"
MAX_DOWNLOADS = 30
MAX_IMAGE_BYTES = 15 * 1024 * 1024
REQUEST_TIMEOUT = (10, 30)
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
CONTENT_TYPE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _reference_dir(product):
    products_root = PRODUCT_ROOT
    directory = (products_root / product / "references").resolve()
    try:
        directory.relative_to(products_root)
    except ValueError as exc:
        raise ValueError("Invalid product reference path") from exc
    return directory


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _rank_scores(reference_dir):
    ranked = _load_json(reference_dir / "ranked.json")
    scores = {}
    for key in ("same", "similar", "design", "premium"):
        for item in ranked.get(key, []):
            reference_id = item.get("reference_id")
            score = item.get("rank_score")
            if reference_id and isinstance(score, (int, float)):
                scores[reference_id] = max(scores.get(reference_id, 0), score)
    return scores


def select_download_candidates(references, reference_dir, limit=MAX_DOWNLOADS):
    scores = _rank_scores(reference_dir)
    candidates = []
    for reference in references:
        image_url = reference.get("image_url")
        thumbnail_url = reference.get("thumbnail_url")
        url = image_url if str(image_url).startswith(("http://", "https://")) else thumbnail_url
        if not str(url).startswith(("http://", "https://")):
            continue
        item = dict(reference)
        item["_download_url"] = url
        item["_rank_score"] = scores.get(reference.get("reference_id"), 0)
        candidates.append(item)
    candidates.sort(
        key=lambda item: (
            -item["_rank_score"],
            0 if item.get("match_type") == "same" else 1,
            item.get("reference_id", ""),
        )
    )
    return candidates[: min(max(int(limit), 0), MAX_DOWNLOADS)]


def _safe_reference_id(value):
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(value or "")).strip("_")
    return cleaned or "reference"


def _extension(response, url):
    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
    if content_type in CONTENT_TYPE_EXTENSIONS:
        return CONTENT_TYPE_EXTENSIONS[content_type]
    suffix = Path(urlsplit(url).path).suffix.lower()
    if suffix in SUPPORTED_EXTENSIONS:
        return ".jpg" if suffix == ".jpeg" else suffix
    guessed = mimetypes.guess_extension(content_type) if content_type else None
    return guessed if guessed in SUPPORTED_EXTENSIONS else ".jpg"


def _download(url, destination_stem, request_get=requests.get):
    response = request_get(
        url,
        stream=True,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": "AI-Product-Studio/2.0"},
    )
    response.raise_for_status()
    content_type = response.headers.get("content-type", "").lower()
    if content_type and not content_type.startswith("image/"):
        raise ValueError(f"Remote content is not an image: {content_type.split(';', 1)[0]}")
    extension = _extension(response, url)
    destination = destination_stem.with_suffix(extension)
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    size = 0
    try:
        with temporary.open("wb") as handle:
            for chunk in response.iter_content(64 * 1024):
                if not chunk:
                    continue
                size += len(chunk)
                if size > MAX_IMAGE_BYTES:
                    raise ValueError("Remote image exceeds 15 MB limit")
                digest.update(chunk)
                handle.write(chunk)
        if size == 0:
            raise ValueError("Remote image is empty")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    finally:
        response.close()
    return destination, digest.hexdigest()


def _status(reference_dir, **updates):
    path = reference_dir / "intelligence_status.json"
    current = _load_json(path, {"schema_version": SCHEMA_VERSION})
    current.update({"schema_version": SCHEMA_VERSION, "updated_at": datetime.now().isoformat(), **updates})
    _write_json(path, current)
    return current


def download_reference_images(product, limit=MAX_DOWNLOADS, request_get=None):
    reference_dir = _reference_dir(product)
    references_path = reference_dir / "references.json"
    if not references_path.exists():
        raise FileNotFoundError(f"Missing references: {references_path}")
    source = _load_json(references_path)
    references = source.get("references", [])
    candidates = select_download_candidates(references, reference_dir, limit)
    images_dir = reference_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    downloader = request_get or requests.get
    image_index = []
    hashes = {}
    downloaded = 0
    failed = 0
    duplicates = 0
    by_id = {item.get("reference_id"): item for item in references}
    for candidate in candidates:
        reference_id = candidate.get("reference_id")
        reference = by_id.get(reference_id)
        if not reference_id or reference is None:
            continue
        try:
            local_path, sha256 = _download(
                candidate["_download_url"],
                images_dir / _safe_reference_id(reference_id),
                request_get=downloader,
            )
            duplicate_of = hashes.get(sha256)
            if duplicate_of:
                local_path.unlink(missing_ok=True)
                master = next(
                    item for item in image_index if item["reference_id"] == duplicate_of
                )
                local_image = master["local_image"]
                duplicates += 1
            else:
                hashes[sha256] = reference_id
                local_image = str(local_path)
            reference["local_image"] = local_image
            reference["image_download_status"] = "success"
            reference.pop("image_download_error", None)
            image_index.append(
                {
                    "reference_id": reference_id,
                    "local_image": local_image,
                    "sha256": sha256,
                    "duplicate_of": duplicate_of,
                    "status": "success",
                }
            )
            downloaded += 1
        except Exception as exc:
            reference["image_download_status"] = "failed"
            reference["image_download_error"] = str(exc)
            image_index.append(
                {
                    "reference_id": reference_id,
                    "local_image": "",
                    "sha256": "",
                    "duplicate_of": None,
                    "status": "failed",
                    "error": str(exc),
                }
            )
            failed += 1

    index_data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "images": image_index,
    }
    _write_json(reference_dir / "image_index.json", index_data)
    _write_json(references_path, source)
    _status(
        reference_dir,
        candidates=len(candidates),
        downloaded=downloaded,
        download_failed=failed,
        exact_duplicates=duplicates,
        status="downloaded" if downloaded else "failed",
    )
    return index_data


def main():
    product = get_product()
    download_reference_images(product)
    print(_reference_dir(product) / "image_index.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
