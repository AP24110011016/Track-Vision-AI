"""
Safe file storage.

Rules followed here:
  * Uploaded filenames are never used on disk; we generate random names.
  * The real file content is checked (Pillow decodes images, PDFs need the
    %PDF- signature), not just the extension.
  * Images are re-encoded as PNG, which drops any extra embedded data.
  * Every path is resolved and checked to stay inside STORAGE_ROOT.
"""
import io
import re
import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, UnidentifiedImageError

from backend.utils.responses import ApiError

# Stop Pillow from decoding decompression-bomb images.
Image.MAX_IMAGE_PIXELS = 4096 * 4096

MIN_IMAGE_SIDE = 32
MAX_IMAGE_SIDE = 4096


def storage_root():
    root = Path(current_app.config["STORAGE_ROOT"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_storage_path(relative_path, must_exist=False):
    """
    Turn a stored relative path into an absolute path, refusing traversal.
    must_exist=True (used when serving files) turns a missing file into a clean 404
    instead of a server error, e.g. if the storage folder was cleared.
    """
    if not relative_path:
        raise ApiError("File not found.", 404, "not_found")
    root = storage_root()
    full_path = (root / relative_path).resolve()
    if root not in full_path.parents:
        raise ApiError("File not found.", 404, "not_found")
    if must_exist and not full_path.is_file():
        raise ApiError("File not found.", 404, "not_found")
    return full_path


def safe_display_name(filename, fallback="file"):
    """A cleaned-up name for display only (never used as a path)."""
    name = Path(filename or "").name
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip()[:120]
    return name or fallback


def _extension(filename):
    return Path(filename or "").suffix.lower().lstrip(".")


def validate_image_bytes(raw_bytes):
    """
    Decode the bytes with Pillow and return an RGB/RGBA PIL image.
    Raises ApiError for corrupted, unsupported or oversized images.
    """
    if not raw_bytes:
        raise ApiError("The uploaded file is empty.", 422, "invalid_file")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()  # checks file structure without decoding pixels
        image = Image.open(io.BytesIO(raw_bytes))
        image.load()        # fully decode: catches truncated files
    except Image.DecompressionBombError:
        raise ApiError("The image is too large.", 422, "invalid_file")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise ApiError("The file is not a valid or supported image.", 422, "invalid_file")

    if image.format not in ("PNG", "JPEG", "WEBP"):
        raise ApiError("Only PNG, JPEG and WEBP images are supported.", 422, "invalid_file")
    width, height = image.size
    if min(width, height) < MIN_IMAGE_SIDE or max(width, height) > MAX_IMAGE_SIDE:
        raise ApiError(f"Image sides must be between {MIN_IMAGE_SIDE} and {MAX_IMAGE_SIDE} pixels.",
                       422, "invalid_file")
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() or image.mode == "P" else "RGB")
    return image


def _write_png(image, relative_dir):
    folder = storage_root() / relative_dir
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.png"
    target = folder / filename
    image.save(target, format="PNG", optimize=True)
    relative_path = f"{relative_dir}/{filename}"
    return relative_path, target.stat().st_size


def save_uploaded_image(file_storage, relative_dir):
    """Validate an uploaded image (werkzeug FileStorage) and store it as PNG."""
    if file_storage is None or not file_storage.filename:
        raise ApiError("Please choose an image file.", 422, "validation_error", {"file": "No file uploaded."})
    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if _extension(file_storage.filename) not in allowed:
        raise ApiError("Only PNG, JPG and WEBP images are allowed.", 422, "invalid_file")
    image = validate_image_bytes(file_storage.read())
    relative_path, size = _write_png(image, relative_dir)
    return {
        "relative_path": relative_path,
        "width": image.width,
        "height": image.height,
        "file_size": size,
        "mime_type": "image/png",
        "display_name": safe_display_name(file_storage.filename, "image"),
    }


def save_image_bytes(raw_bytes, relative_dir):
    """Validate image bytes from the generation service and store them as PNG."""
    image = validate_image_bytes(raw_bytes)
    relative_path, size = _write_png(image.convert("RGB"), relative_dir)
    return {"relative_path": relative_path, "width": image.width, "height": image.height,
            "file_size": size, "mime_type": "image/png"}


def save_guideline_file(file_storage, relative_dir):
    """Store a PDF / TXT / MD brand-guideline document after checking its content."""
    if file_storage is None or not file_storage.filename:
        raise ApiError("Please choose a guideline file.", 422, "validation_error", {"file": "No file uploaded."})
    extension = _extension(file_storage.filename)
    if extension not in current_app.config["ALLOWED_GUIDELINE_EXTENSIONS"]:
        raise ApiError("Guidelines must be PDF, TXT or MD files.", 422, "invalid_file")
    raw = file_storage.read()
    if not raw:
        raise ApiError("The uploaded file is empty.", 422, "invalid_file")
    if extension == "pdf":
        if not raw.startswith(b"%PDF-"):
            raise ApiError("The file is not a valid PDF.", 422, "invalid_file")
        mime = "application/pdf"
    else:
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ApiError("Text guidelines must be UTF-8 encoded.", 422, "invalid_file")
        mime = "text/plain" if extension == "txt" else "text/markdown"

    folder = storage_root() / relative_dir
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    (folder / filename).write_bytes(raw)
    return {
        "relative_path": f"{relative_dir}/{filename}",
        "file_size": len(raw),
        "mime_type": mime,
        "display_name": safe_display_name(file_storage.filename, "guideline"),
    }


def delete_stored_file(relative_path):
    """Delete a stored file if it exists (used when a brand or asset is deleted)."""
    try:
        path = resolve_storage_path(relative_path)
    except ApiError:
        return
    if path.is_file():
        path.unlink()
