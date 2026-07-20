from __future__ import annotations

import io
import base64
import os
import re
from typing import Optional

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image

from models.schemas import FarmerData, LandParcel
from utils.photo_utils import cover_crop_square, PHOTO_PX
from utils.text_format import (
    build_card_address,
    format_address_display,
    format_aadhaar,
    format_area,
    format_co,
    format_dob,
    format_field_value,
    format_name,
    format_state,
    format_survey_no_display,
)

CARD_W = 85.6 * mm
CARD_H = 53.98 * mm

# Live preview / print output (px per card face)
CARD_PX_W = 482
CARD_PX_H = 309

# A4 sheet — front card left, back card right (sample layout)
A4_W = 210 * mm
A4_H = 297 * mm
CARD_GAP = 10 * mm
PAGE_MARGIN_TOP = 15 * mm
PAGE_MARGIN_H = (A4_W - 2 * CARD_W - CARD_GAP) / 2


def _card_layout_origins() -> tuple[tuple[float, float], tuple[float, float]]:
    """Bottom-left (x, y) for front (left) and back (right) on A4."""
    y = A4_H - PAGE_MARGIN_TOP - CARD_H
    x_front = PAGE_MARGIN_H
    x_back = PAGE_MARGIN_H + CARD_W + CARD_GAP
    return (x_front, y), (x_back, y)

# Passport photo frame — aligned to reference AgriStack kisan_card PDF
PHOTO_X = 3.9 * mm
PHOTO_Y = 13.4 * mm
PHOTO_W = 23.2 * mm
PHOTO_H = 23.2 * mm

# Colors sampled from AgriStack card_background.png template
GREEN = colors.HexColor("#48775B")
GREEN_DARK = colors.HexColor("#346548")
ORANGE = colors.HexColor("#F7941D")
CREAM = colors.HexColor("#FAFAF7")
BLACK = colors.HexColor("#000000")
LABEL_GREEN = colors.HexColor("#48775B")
TEXT_BLACK = colors.HexColor("#1A1A1A")
TABLE_HEADER = colors.HexColor("#E8F5E0")
TABLE_BORDER = colors.HexColor("#B8D4A8")
WHITE = colors.white

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
FONT_DIR = os.path.join(ASSETS_DIR, "fonts")
BG_TEMPLATE = os.path.join(ASSETS_DIR, "templates", "card_background.png")

_bg_reader: Optional[ImageReader] = None

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_HI = "Helvetica"
FONT_HI_BOLD = "Helvetica-Bold"

# Front card typography — Priyanshu / AgriStack reference
LABEL_SIZE = 7
VALUE_SIZE = 7
NAME_VALUE_SIZE = 7
FARMER_ID_SIZE = 9
LABEL_COL_W = 15 * mm
FIELD_X = 28 * mm
FIELD_TOP = 18.55 * mm
FIELD_GAP = 4 * mm
FARMER_ID_Y = 9.8 * mm
VALUE_MAX_W = 18 * mm

# Back card — match reference screenshot (State | Sub Dist | Village | Survey No | Area)
BACK_COL_X = [3.5 * mm, 20 * mm, 30.5 * mm, 40 * mm, 56 * mm]
BACK_COL_WIDTHS = [16 * mm, 8 * mm, 9 * mm, 15 * mm, 28 * mm]
BACK_HEADER_SIZE = 5.5
BACK_DATA_SIZE = 5
BACK_ROW_GAP = 2.5 * mm
BACK_HEADER_GAP = 3.4 * mm
BACK_MAX_ROWS = 7


def _register_fonts():
    global FONT, FONT_BOLD, FONT_HI, FONT_HI_BOLD
    latin = [
        (r"C:\Windows\Fonts\arial.ttf", "Arial", r"C:\Windows\Fonts\arialbd.ttf", "Arial-Bold"),
        (r"C:\Windows\Fonts\calibri.ttf", "Calibri", r"C:\Windows\Fonts\calibrib.ttf", "Calibri-Bold"),
    ]
    for regular, name, bold_path, bold_name in latin:
        if not os.path.exists(regular):
            continue
        try:
            pdfmetrics.registerFont(TTFont(name, regular))
            FONT = name
            FONT_BOLD = bold_name if os.path.exists(bold_path) else name
            if os.path.exists(bold_path):
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            break
        except Exception:
            continue

    hindi = [
        (os.path.join(FONT_DIR, "Nirmala.ttf"), "Nirmala", os.path.join(FONT_DIR, "NirmalaB.ttf"), "NirmalaB"),
        (r"C:\Windows\Fonts\NirmalaUI.ttf", "NirmalaUI", r"C:\Windows\Fonts\NirmalaUIB.ttf", "NirmalaUIB"),
        (r"C:\Windows\Fonts\Nirmala.ttf", "Nirmala", r"C:\Windows\Fonts\NirmalaB.ttf", "NirmalaB"),
    ]
    for regular, name, bold_path, bold_name in hindi:
        if not os.path.exists(regular):
            continue
        try:
            pdfmetrics.registerFont(TTFont(name, regular))
            FONT_HI = name
            FONT_HI_BOLD = bold_name if os.path.exists(bold_path) else name
            if os.path.exists(bold_path):
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            break
        except Exception:
            continue


_register_fonts()


def _has_devanagari(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text or ""))


def _font_for_text(text: str, bold: bool = False) -> str:
    if _has_devanagari(text):
        return FONT_HI_BOLD if bold else FONT_HI
    return FONT_BOLD if bold else FONT


def _get_background_reader() -> Optional[ImageReader]:
    global _bg_reader
    if _bg_reader is not None:
        return _bg_reader
    if os.path.exists(BG_TEMPLATE):
        try:
            _bg_reader = ImageReader(BG_TEMPLATE)
            return _bg_reader
        except Exception:
            pass
    return None


def _draw_card_background(c, w: float, h: float):
    """Draw official AgriStack template background (farmer art, header, footer)."""
    bg = _get_background_reader()
    if bg:
        c.drawImage(bg, 0, 0, width=w, height=h, preserveAspectRatio=False, mask="auto")
        return
    _draw_bg_texture_fallback(c, w, h)
    _draw_header_fallback(c, w, h)
    _draw_footer_fallback(c, w)


def _draw_bg_texture_fallback(c, w: float, h: float):
    c.setFillColor(CREAM)
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.saveState()
    c.setFillColor(colors.HexColor("#E8EDE3"))
    try:
        c.setFillAlpha(0.35)
    except Exception:
        pass
    c.rect(0, 0, w, h * 0.55, fill=1, stroke=0)
    c.restoreState()


def _decode_photo(photo_base64: Optional[str]) -> Optional[ImageReader]:
    if not photo_base64:
        return None
    try:
        raw = base64.b64decode(photo_base64)
        pil = cover_crop_square(Image.open(io.BytesIO(raw)), PHOTO_PX)
        buf = io.BytesIO()
        pil.save(buf, format="JPEG", quality=92)
        buf.seek(0)
        return ImageReader(buf)
    except Exception:
        return None


def _draw_passport_photo(c, photo_reader: Optional[ImageReader]):
    """Draw passport photo flush in template slot (no extra border or padding)."""
    if not photo_reader:
        return
    c.saveState()
    clip = c.beginPath()
    clip.rect(PHOTO_X, PHOTO_Y, PHOTO_W, PHOTO_H)
    c.clipPath(clip, stroke=0, fill=0)
    c.drawImage(
        photo_reader,
        PHOTO_X,
        PHOTO_Y,
        PHOTO_W,
        PHOTO_H,
        preserveAspectRatio=False,
        mask="auto",
    )
    c.restoreState()


def _make_qr_payload(data: FarmerData) -> str:
    """QR scan par Farmer Name aur Farmer Enrollment Number readable dikhein."""
    name = format_name(data.name)
    fid = format_field_value(data.farmer_id)
    lines = []
    if name != "—":
        lines.append(f"Farmer Name:{name}")
    if fid != "—":
        lines.append(f"Farmer Enrollment Number:{fid}")
    return "\n".join(lines) if lines else "kisan-card"


def _make_qr_image(data: FarmerData) -> ImageReader:
    from qrcode.constants import ERROR_CORRECT_M

    payload = _make_qr_payload(data)
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=5,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1A1A1A", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def _draw_corner_wave(c, w: float, h: float):
    c.saveState()
    c.setFillColor(GREEN)
    path = c.beginPath()
    path.moveTo(0, 0)
    path.lineTo(0, 14 * mm)
    path.curveTo(8 * mm, 12 * mm, 18 * mm, 8 * mm, 22 * mm, 0)
    path.lineTo(0, 0)
    c.drawPath(path, fill=1, stroke=0)
    c.restoreState()


def _draw_sprout(c, x: float, y: float):
    c.saveState()
    c.setFillColor(WHITE)
    c.setStrokeColor(WHITE)
    c.setLineWidth(0.8)
    c.circle(x, y, 1.2 * mm, fill=0, stroke=1)
    c.line(x, y, x, y + 3 * mm)
    c.line(x, y + 2 * mm, x - 1.5 * mm, y + 3.5 * mm)
    c.line(x, y + 2 * mm, x + 1.5 * mm, y + 3.5 * mm)
    c.restoreState()


def _draw_header_fallback(c, w: float, h: float):
    c.setFillColor(GREEN)
    c.setFont(FONT_BOLD, 7.5)
    c.drawString(4 * mm, h - 7 * mm, "Agri")
    c.setFillColor(ORANGE)
    c.drawString(11.5 * mm, h - 7 * mm, "Stack")
    c.setFillColor(GREEN_DARK)
    c.setFont(FONT_HI_BOLD, 11)
    c.drawCentredString(w / 2, h - 8 * mm, "मेरा किसान कार्ड")
    c.setFillColor(GREEN)
    c.circle(w / 2, h - 11.5 * mm, 0.8 * mm, fill=1, stroke=0)
    c.setFillColor(GREEN)
    c.setFont(FONT_BOLD, 7.5)
    c.drawRightString(w - 14 * mm, h - 7 * mm, "Agri")
    c.setFillColor(ORANGE)
    c.drawRightString(w - 4 * mm, h - 7 * mm, "Card")


def _draw_footer_fallback(c, w: float):
    _draw_corner_wave(c, w, 0)
    c.setFillColor(WHITE)
    c.setFont(FONT_HI, 5.5)
    c.drawString(7 * mm, 3.5 * mm, "किसान समृद्ध, देश समृद्ध")
    _draw_sprout(c, 4 * mm, 5 * mm)


def _draw_field(
    c,
    x: float,
    y: float,
    label: str,
    value: str,
    label_size=LABEL_SIZE,
    value_size=VALUE_SIZE,
    format_fn=None,
    value_bold=False,
    max_value_w: float = VALUE_MAX_W,
):
    c.setFillColor(LABEL_GREEN)
    c.setFont(FONT_BOLD, label_size)
    c.drawString(x, y, f"{label} :")
    display = (format_fn or format_field_value)(value)
    font = _font_for_text(display, value_bold)
    size = NAME_VALUE_SIZE if value_bold else value_size
    display = _fit_column_text(display, font, size, max_value_w)
    c.setFillColor(BLACK)
    c.setFont(font, size)
    c.drawString(x + LABEL_COL_W, y, display)


def _fit_column_text(text: str, font: str, size: float, max_width: float) -> str:
    s = (text or "").strip() or "—"
    if pdfmetrics.stringWidth(s, font, size) <= max_width:
        return s
    trimmed = s
    while trimmed and pdfmetrics.stringWidth(trimmed + "…", font, size) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + "…") if trimmed else "—"


def _get_parcels(data: FarmerData) -> list[LandParcel]:
    if data.land_parcels:
        return data.land_parcels
    if data.survey_no or data.area:
        return [
            LandParcel(
                state=data.state,
                sub_district=data.sub_district,
                village=data.village,
                survey_no=data.survey_no,
                area=data.area,
            )
        ]
    return []


def _wrap_text_lines(text: str, font: str, size: float, max_width: float, max_lines: int = 2) -> list[str]:
    words = text.split()
    if not words:
        return ["—"]
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if pdfmetrics.stringWidth(trial, font, size) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) == max_lines and len(words) > len(" ".join(lines).split()):
        lines[-1] = lines[-1][: max(0, len(lines[-1]) - 1)] + "…"
    return lines or ["—"]


def draw_front_card(
    c: canvas.Canvas,
    data: FarmerData,
    photo_reader: Optional[ImageReader],
    origin_x: float = 0,
    origin_y: float = 0,
):
    c.saveState()
    c.translate(origin_x, origin_y)
    w, h = CARD_W, CARD_H
    _draw_card_background(c, w, h)
    _draw_passport_photo(c, photo_reader)

    fx = FIELD_X
    y = h - FIELD_TOP
    gap = FIELD_GAP

    fields = [
        ("Name", data.name, format_name, True),
        ("C/O", data.father_name, format_co, False),
        ("DOB", data.dob, format_dob, False),
        ("Gender", data.gender, format_field_value, False),
        ("Mobile", data.mobile, format_field_value, False),
        ("Aadhar", data.aadhaar, format_aadhaar, False),
    ]
    for label, value, fmt, bold in fields:
        _draw_field(c, fx, y, label, value, format_fn=fmt, value_bold=bold)
        y -= gap

    c.setFillColor(BLACK)
    c.setFont(FONT_BOLD, FARMER_ID_SIZE)
    fid = format_field_value(data.farmer_id)
    c.drawString(fx, FARMER_ID_Y, f"Farmer ID : {fid}")

    parcels = _get_parcels(data)
    land_count = len(parcels) if parcels else 0

    qr_size = 18 * mm
    qr_x = 63 * mm
    qr_y = 14.5 * mm
    try:
        c.drawImage(_make_qr_image(data), qr_x, qr_y, qr_size, qr_size, mask="auto")
    except Exception:
        c.rect(qr_x, qr_y, qr_size, qr_size, fill=0, stroke=1)

    if land_count > 0:
        c.setFillColor(BLACK)
        c.setFont(FONT, 6)
        c.drawRightString(qr_x + qr_size, qr_y - 3.6 * mm, f"No. of Land : {land_count}")
    c.restoreState()


def draw_back_card(
    c: canvas.Canvas,
    data: FarmerData,
    origin_x: float = 0,
    origin_y: float = 0,
):
    c.saveState()
    c.translate(origin_x, origin_y)
    w, h = CARD_W, CARD_H
    _draw_card_background(c, w, h)

    addr_label_x = 4 * mm
    addr_value_x = 18 * mm
    addr_y = h - 13.5 * mm
    addr_max_w = w - addr_value_x - 3 * mm

    c.setFillColor(BLACK)
    c.setFont(FONT_BOLD, 7)
    c.drawString(addr_label_x, addr_y, "Address :")

    addr = build_card_address(data.address, data.village, data.sub_district, data.state)

    c.setFont(FONT, 6)
    if addr != "—" and pdfmetrics.stringWidth(addr, FONT, 6) <= addr_max_w:
        c.setFont(FONT, 6)
        c.setFillColor(BLACK)
        c.drawString(addr_value_x, addr_y, addr)
        addr_lines = [addr]
    else:
        addr_lines = _wrap_text_lines(addr, FONT, 5.5, addr_max_w, max_lines=3)
        for i, line in enumerate(addr_lines):
            ly = addr_y - i * 2.6 * mm
            c.setFont(FONT, 5.5)
            c.setFillColor(BLACK)
            c.drawString(addr_value_x, ly, line)

    parcels = _get_parcels(data)
    if not parcels:
        parcels = [LandParcel(state=data.state, sub_district=data.sub_district,
                              village=data.village, survey_no="—", area="—")]

    cols = ["State", "Sub Dist", "Village", "Survey No", "Area"]
    header_y = addr_y - len(addr_lines) * 2.6 * mm - 2.5 * mm
    max_rows = min(len(parcels), BACK_MAX_ROWS)

    c.setFont(FONT_BOLD, BACK_HEADER_SIZE)
    c.setFillColor(BLACK)
    for i, col in enumerate(cols):
        c.drawString(BACK_COL_X[i], header_y, col)

    for r in range(max_rows):
        p = parcels[r]
        row_y = header_y - BACK_HEADER_GAP - r * BACK_ROW_GAP
        values = [
            format_state(p.state or data.state or ""),
            p.sub_district or data.sub_district or "",
            p.village or data.village or "",
            format_survey_no_display(p.survey_no or ""),
            format_area(p.area or ""),
        ]
        for i, val in enumerate(values):
            font = _font_for_text(val)
            text = _fit_column_text(val, font, BACK_DATA_SIZE, BACK_COL_WIDTHS[i])
            c.setFont(font, BACK_DATA_SIZE)
            c.setFillColor(BLACK)
            c.drawString(BACK_COL_X[i], row_y, text)
    c.restoreState()


def generate_card_pdf(data: FarmerData, photo_base64: Optional[str] = None) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    photo_reader = _decode_photo(photo_base64)
    (fx, fy), (bx, by) = _card_layout_origins()
    draw_front_card(c, data, photo_reader, fx, fy)
    draw_back_card(c, data, bx, by)
    c.save()
    buffer.seek(0)
    return buffer.read()


def _fitz_clip(page_height: float, ox: float, oy: float) -> "fitz.Rect":
    """ReportLab uses bottom-left origin; PyMuPDF clip uses top-left."""
    import fitz

    return fitz.Rect(ox, page_height - oy - CARD_H, ox + CARD_W, page_height - oy)


def _resize_card_image(img: Image.Image) -> Image.Image:
    if img.size == (CARD_PX_W, CARD_PX_H):
        return img
    return img.resize((CARD_PX_W, CARD_PX_H), Image.LANCZOS)


def generate_preview_images(data: FarmerData, photo_base64: Optional[str] = None, dpi: int = 250) -> dict[str, str]:
    import fitz

    pdf_bytes = generate_card_pdf(data, photo_base64)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    page_h = page.rect.height
    (fx, fy), (bx, by) = _card_layout_origins()
    result = {}
    for key, ox, oy in [("front", fx, fy), ("back", bx, by)]:
        clip = _fitz_clip(page_h, ox, oy)
        pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
        img = _resize_card_image(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        result[key] = base64.b64encode(buf.getvalue()).decode("utf-8")
    doc.close()
    return result


def generate_card_jpeg(data: FarmerData, photo_base64: Optional[str] = None, dpi: int = 300) -> bytes:
    """Full A4 sheet as JPEG (front left, back right) — same layout as PDF."""
    import fitz

    pdf_bytes = generate_card_pdf(data, photo_base64)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    doc.close()
    buf.seek(0)
    return buf.read()
