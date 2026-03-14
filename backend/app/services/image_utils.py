from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

try:
    from pillow_heif import register_heif_opener
except Exception:  # pragma: no cover - optional dependency guard
    register_heif_opener = None
else:  # pragma: no branch - one-time registration
    register_heif_opener()


def load_raster_image(path: str | Path) -> Image.Image:
    try:
        with Image.open(path) as image:
            image.load()
            normalized = ImageOps.exif_transpose(image)
            return normalized.convert("RGB")
    except UnidentifiedImageError as exc:
        raise ValueError(
            "Unsupported or unreadable image file. Try PNG, JPG, HEIC, or PDF."
        ) from exc


def render_preview_image(image: Image.Image, *, max_dimension: int = 1800) -> bytes:
    preview = image.copy()
    preview.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    preview.save(buffer, format="JPEG", quality=88, optimize=True)
    return buffer.getvalue()
