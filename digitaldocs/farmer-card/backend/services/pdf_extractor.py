from __future__ import annotations

import io
import re
import fitz
import pdfplumber


def _extract_fitz_blocks(pdf_bytes: bytes, max_pages: int = 6) -> str:
    lines: list[str] = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_limit = min(len(doc), max_pages)
        for i in range(page_limit):
            page = doc[i]
            blocks = page.get_text("blocks")
            for block in blocks:
                if len(block) >= 5 and block[4]:
                    text = str(block[4]).strip()
                    if text:
                        lines.append(text)
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = [s.get("text", "").strip() for s in line.get("spans", [])]
                    joined = " ".join(s for s in spans if s)
                    if joined:
                        lines.append(joined)
        doc.close()
    except Exception:
        pass
    return "\n".join(lines)


def _extract_tables(pdf_bytes: bytes) -> str:
    rows_text: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables() or []
                for table in tables:
                    for row in table:
                        if not row:
                            continue
                        cells = [str(c).strip() for c in row if c and str(c).strip()]
                        if not cells:
                            continue
                        if len(cells) == 2:
                            rows_text.append(f"{cells[0]}: {cells[1]}")
                        else:
                            rows_text.append(" | ".join(cells))
    except Exception:
        pass
    return "\n".join(rows_text)


def _extract_key_value_pairs(pdf_bytes: bytes) -> str:
    """Extract label-value pairs using pdfplumber word positions."""
    pairs: list[str] = []
    label_hints = re.compile(
        r"(name|father|husband|care|aadhaar|mobile|gender|dob|birth|address|state|district|village|survey|khasra|area|hectare|enrollment|registration|farmer)",
        re.I,
    )
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                words = page.extract_words(x_tolerance=3, y_tolerance=3) or []
                if not words:
                    continue

                lines: dict[int, list[dict]] = {}
                for w in words:
                    y_key = round(w["top"] / 4) * 4
                    lines.setdefault(y_key, []).append(w)

                for y_key in sorted(lines.keys()):
                    row = sorted(lines[y_key], key=lambda w: w["x0"])
                    text = " ".join(w["text"] for w in row).strip()
                    if text and label_hints.search(text):
                        pairs.append(text)
                        if ":" not in text and len(row) >= 2:
                            mid = len(row) // 2
                            left = " ".join(w["text"] for w in row[:mid]).strip()
                            right = " ".join(w["text"] for w in row[mid:]).strip()
                            if left and right:
                                pairs.append(f"{left}: {right}")
    except Exception:
        pass
    return "\n".join(pairs)


def extract_embedded_text_fast(pdf_bytes: bytes) -> str:
    """Fast path: PyMuPDF text + blocks (no pdfplumber). Cloud-safe latency."""
    segments: list[str] = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_limit = min(len(doc), 6)
        for i in range(page_limit):
            page_text = doc[i].get_text("text")
            if page_text:
                segments.append(page_text)
        doc.close()
    except Exception:
        pass
    # Blocks often keep label/value on clearer separate lines than plain text
    blocks = _extract_fitz_blocks(pdf_bytes)
    if blocks:
        segments.append(blocks)
    seen: set[str] = set()
    unique: list[str] = []
    for segment in segments:
        segment = segment.strip()
        if segment and segment not in seen:
            seen.add(segment)
            unique.append(segment)
    return "\n\n".join(unique).strip()


def extract_embedded_text(pdf_bytes: bytes, *, fast: bool = False) -> str:
    """Extract text using multiple strategies and merge for best coverage."""
    if fast:
        return extract_embedded_text_fast(pdf_bytes)

    segments: list[str] = []

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page in doc:
            page_text = page.get_text("text")
            if page_text:
                segments.append(page_text)
        doc.close()
    except Exception:
        pass

    segments.append(_extract_fitz_blocks(pdf_bytes))
    segments.append(_extract_tables(pdf_bytes))
    segments.append(_extract_key_value_pairs(pdf_bytes))

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    segments.append(page_text)
    except Exception:
        pass

    seen: set[str] = set()
    unique: list[str] = []
    for segment in segments:
        segment = segment.strip()
        if segment and segment not in seen:
            seen.add(segment)
            unique.append(segment)

    return "\n\n".join(unique).strip()
