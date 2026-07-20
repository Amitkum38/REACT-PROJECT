"""Shared farmer photo sizing — matches AgriStack Kisan Card passport frame."""
from __future__ import annotations

from PIL import Image

# Farmer photo (portrait 220 × 250 px).
PHOTO_W_PX = 220
PHOTO_H_PX = 250

# Backwards-compatible square size (some callers still import PHOTO_PX).
PHOTO_PX = PHOTO_W_PX


def cover_crop(pil_image: Image.Image, target_w: int = PHOTO_W_PX, target_h: int = PHOTO_H_PX) -> Image.Image:
    """Crop to target aspect ratio (object-fit: cover) without distortion, then resize.

    Portrait photos keep the face near the top instead of a vertical center crop.
    """
    img = pil_image.convert("RGB")
    w, h = img.size
    if w == 0 or h == 0:
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    target_ratio = target_w / target_h
    src_ratio = w / h

    if src_ratio > target_ratio:
        new_w = int(round(h * target_ratio))
        left = (w - new_w) // 2
        box = (left, 0, left + new_w, h)
    else:
        new_h = int(round(w / target_ratio))
        top = 0 if h > w * 1.05 else (h - new_h) // 2
        box = (0, top, w, top + new_h)

    img = img.crop(box)
    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)


def cover_crop_square(pil_image: Image.Image, size: int = PHOTO_W_PX) -> Image.Image:
    """Center-crop to square and resize (kept for compatibility)."""
    return cover_crop(pil_image, size, size)
