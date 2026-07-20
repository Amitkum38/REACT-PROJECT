from __future__ import annotations

import io
import fitz
import numpy as np
import cv2
from PIL import Image

from utils.tesseract_config import configure_tesseract, get_ocr_languages

TESSERACT_AVAILABLE = False
_OCR_READY = False
_OCR_ERROR: str | None = None

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
    _OCR_READY, _OCR_ERROR = configure_tesseract()
except ImportError:
    pass


def _page_to_image(page: fitz.Page, dpi: int = 300) -> np.ndarray:
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)


def _preprocess_for_ocr(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return thresh


def ocr_pdf(pdf_bytes: bytes, dpi: int | None = None, max_pages: int | None = None) -> tuple[str, list[str]]:
    """Run local Tesseract OCR on each PDF page."""
    import os

    warnings: list[str] = []

    if not TESSERACT_AVAILABLE:
        warnings.append("pytesseract not installed")
        return "", warnings

    global _OCR_READY, _OCR_ERROR
    if not _OCR_READY:
        _OCR_READY, _OCR_ERROR = configure_tesseract()

    if not _OCR_READY:
        warnings.append(_OCR_ERROR or "Tesseract OCR engine not available")
        return "", warnings

    if dpi is None:
        dpi = int(os.environ.get("OCR_DPI", "200"))
    if max_pages is None:
        max_pages = int(os.environ.get("OCR_MAX_PAGES", "2"))

    texts: list[str] = []
    lang = get_ocr_languages()

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_count = min(len(doc), max(1, max_pages))
        for page_num in range(page_count):
            page = doc[page_num]
            image = _page_to_image(page, dpi=dpi)
            processed = _preprocess_for_ocr(image)
            pil_img = Image.fromarray(processed)
            try:
                text = pytesseract.image_to_string(
                    pil_img,
                    lang=lang,
                    config="--psm 6 --oem 3",
                )
                if text.strip():
                    texts.append(text)
            except pytesseract.TesseractNotFoundError:
                warnings.append(
                    "Tesseract OCR engine not found. Reinstall from "
                    "https://github.com/UB-Mannheim/tesseract/wiki"
                )
                doc.close()
                return "", warnings
            except Exception as exc:
                if "hin" in str(exc).lower():
                    try:
                        text = pytesseract.image_to_string(
                            pil_img, lang="eng", config="--psm 6 --oem 3"
                        )
                        if text.strip():
                            texts.append(text)
                        continue
                    except Exception:
                        pass
                warnings.append(f"OCR failed on page {page_num + 1}: {exc}")
        if len(doc) > page_count:
            warnings.append(f"OCR limited to first {page_count} page(s) for cloud speed.")
        doc.close()
    except Exception as exc:
        warnings.append(f"OCR processing error: {exc}")

    return "\n".join(texts).strip(), warnings


def is_tesseract_available() -> bool:
    if not TESSERACT_AVAILABLE:
        return False
    global _OCR_READY
    if not _OCR_READY:
        _OCR_READY, _ = configure_tesseract()
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False
