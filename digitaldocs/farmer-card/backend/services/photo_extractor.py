from __future__ import annotations

import io
import base64
import fitz
import numpy as np
import cv2
from PIL import Image
from typing import Optional


from utils.photo_utils import cover_crop, PHOTO_W_PX, PHOTO_H_PX


def _image_to_base64(pil_image: Image.Image, fmt: str = "JPEG") -> str:
    buffer = io.BytesIO()
    pil_image.save(buffer, format=fmt, quality=92)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _resize_photo(pil_image: Image.Image) -> Image.Image:
    return cover_crop(pil_image, PHOTO_W_PX, PHOTO_H_PX)


def _score_portrait_candidate(img_array: np.ndarray) -> float:
    """Score image likelihood of being a farmer portrait."""
    h, w = img_array.shape[:2]
    if h < 80 or w < 60:
        return 0.0

    aspect = h / max(w, 1)
    if aspect < 0.9 or aspect > 2.5:
        return 0.0

    area = h * w
    score = min(area / 50000.0, 3.0)

    if 1.1 <= aspect <= 1.6:
        score += 2.0

    gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY) if len(img_array.shape) == 3 else img_array
    variance = float(np.var(gray))
    if 200 < variance < 8000:
        score += 1.5

    return score


def _extract_embedded_images(pdf_bytes: bytes) -> list[tuple[Image.Image, float]]:
    candidates: list[tuple[Image.Image, float]] = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    for page in doc:
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                if not base_image:
                    continue
                img_bytes = base_image["image"]
                pil_img = Image.open(io.BytesIO(img_bytes))
                arr = cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2BGR)
                score = _score_portrait_candidate(arr)
                if score > 0:
                    candidates.append((pil_img, score))
            except Exception:
                continue

    doc.close()
    return candidates


def _extract_from_page_render(pdf_bytes: bytes) -> Optional[Image.Image]:
    """Fallback: detect portrait-like region on rendered first page."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if len(doc) == 0:
        doc.close()
        return None

    page = doc[0]
    mat = fitz.Matrix(2.0, 2.0)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    doc.close()

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best_crop: Optional[np.ndarray] = None
    best_score = 0.0

    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        crop = img_bgr[y : y + h, x : x + w]
        score = _score_portrait_candidate(crop)
        if score > best_score:
            best_score = score
            best_crop = crop

    if best_crop is not None and best_score > 1.5:
        rgb = cv2.cvtColor(best_crop, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)
    return None


def extract_farmer_photo(pdf_bytes: bytes, *, fast: bool = False) -> Optional[str]:
    """Extract farmer photograph from PDF, crop and resize, return base64 JPEG."""
    candidates = _extract_embedded_images(pdf_bytes)

    if candidates:
        candidates.sort(key=lambda x: x[1], reverse=True)
        best = _resize_photo(candidates[0][0])
        return _image_to_base64(best)

    if fast:
        # Skip slow full-page render scan on cloud
        return None

    fallback = _extract_from_page_render(pdf_bytes)
    if fallback:
        return _image_to_base64(_resize_photo(fallback))

    return None
