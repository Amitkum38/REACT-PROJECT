"""Shared farmer photo sizing — matches AgriStack Kisan Card passport frame."""
from __future__ import annotations

from PIL import Image

# Square passport photo (reference card ~24mm × 24mm on CR80)
PHOTO_PX = 240


def cover_crop_square(pil_image: Image.Image, size: int = PHOTO_PX) -> Image.Image:
    """Center-crop to square and resize (object-fit: cover)."""
    img = pil_image.convert("RGB")
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    # Portrait photos: keep face near top instead of vertical center crop.
    top = 0 if h > w * 1.05 else (h - side) // 2
    img = img.crop((left, top, left + side, top + side))
    return img.resize((size, size), Image.Resampling.LANCZOS)
