from __future__ import annotations

import io
import base64
import os
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse

from models.schemas import FarmerData, ExtractionResult, CardGenerateRequest, ValidationResult
from services.pdf_extractor import extract_embedded_text
from services.ocr_service import ocr_pdf, is_tesseract_available
from services.photo_extractor import extract_farmer_photo
from services.field_parser import parse_fields_from_text, get_missing_fields
from services.card_generator import generate_card_pdf, generate_preview_images, generate_card_jpeg
from services.agristack_parser import parse_agristack, merge_agristack
from services.land_table_parser import extract_land_parcels, merge_parcels_into_fields
from utils.validation import validate_farmer_data

from utils.tesseract_config import configure_tesseract, tesseract_version

app = FastAPI(
    title="Mera Kisan Card Generator API",
    description="Extract farmer registry data and generate Kisan cards",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    configure_tesseract()


@app.get("/api/health")
@app.head("/api/health")
def health_check():
    ocr_ok = is_tesseract_available()
    return {
        "status": "ok",
        "ocr_available": ocr_ok,
        "tesseract_version": tesseract_version() if ocr_ok else None,
        "service": "Mera Kisan Card Generator",
    }


@app.post("/api/extract", response_model=ExtractionResult)
async def extract_from_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a valid PDF file")

    try:
        pdf_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {exc}")

    if len(pdf_bytes) < 100:
        raise HTTPException(status_code=400, detail="PDF file is empty or corrupted")

    warnings: list[str] = []
    extraction_method = "embedded_text"

    # Step 1: embedded text + AgriStack-specific parser (priority)
    text = extract_embedded_text(pdf_bytes)
    agri = parse_agristack(pdf_bytes, text)
    parsed = parse_fields_from_text(text)
    parsed = merge_agristack(parsed, agri)
    missing = get_missing_fields(parsed)

    # Step 2: OCR when fields missing OR land table has no Area values
    ocr_text = ""
    pre_parcels = extract_land_parcels(pdf_bytes, text)
    need_land_ocr = bool(pre_parcels) and not any(p.area for p in pre_parcels)

    if missing or need_land_ocr:
        ok, ocr_err = configure_tesseract()
        if not ok and ocr_err:
            warnings.append(ocr_err)
        ocr_text, ocr_warnings = ocr_pdf(pdf_bytes)
        warnings.extend(w for w in ocr_warnings if w not in warnings)

        if ocr_text:
            extraction_method = "ocr" if not text.strip() else "embedded_text+ocr"
            combined = f"{text}\n\n{ocr_text}" if text.strip() else ocr_text
            merged = parse_fields_from_text(combined)
            merged = merge_agristack(merged, parse_agristack(pdf_bytes, combined))
            parsed = merge_agristack(parsed, merged)
            missing = get_missing_fields(parsed)
        elif not text.strip():
            warnings.append("Could not extract text. Please enter details manually.")

    # Photo extraction
    photo_base64 = None
    try:
        photo_base64 = extract_farmer_photo(pdf_bytes)
        if not photo_base64:
            warnings.append("Farmer photo not detected. You may upload a photo manually.")
    except Exception as exc:
        warnings.append(f"Photo extraction failed: {exc}")

    # Land table from PDF — use embedded + OCR text so Area (0.xxx) is found
    combined_text = text
    if ocr_text:
        combined_text = f"{text}\n\n{ocr_text}" if text.strip() else ocr_text
    parcels = extract_land_parcels(pdf_bytes, combined_text)
    parsed = merge_parcels_into_fields(parsed, parcels)
    missing = get_missing_fields(parsed)

    if parcels and not any(p.area for p in parcels):
        warnings.append(
            "Area not found in PDF land table. Upload Farmer Registry PDF (not card export) "
            "or enter Area manually in the form."
        )

    if missing:
        warnings.append(f"Missing fields (editable): {', '.join(missing)}")
    if not parsed.get("name"):
        warnings.append(
            "Farmer Name not found — upload Farmer Registry PDF (not card export) "
            "or enter Name manually in the form."
        )

    # Drop stale OCR warnings when OCR succeeded
    if ocr_text:
        warnings = [
            w for w in warnings
            if "tesseract" not in w.lower() and "ocr engine" not in w.lower()
        ]

    farmer_data = FarmerData(**parsed)
    return ExtractionResult(
        data=farmer_data,
        photo_base64=photo_base64,
        extraction_method=extraction_method,
        missing_fields=missing,
        warnings=warnings,
    )


@app.post("/api/validate", response_model=ValidationResult)
def validate_data(data: FarmerData):
    return validate_farmer_data(data)


@app.post("/api/preview")
def preview_card(request: CardGenerateRequest):
    try:
        images = generate_preview_images(request.data, request.photo_base64)
        return JSONResponse(content=images)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preview generation failed: {exc}")


@app.post("/api/generate-pdf")
def generate_pdf(request: CardGenerateRequest):
    validation = validate_farmer_data(request.data)
    if not validation.valid:
        raise HTTPException(status_code=422, detail={"errors": validation.errors})

    try:
        pdf_bytes = generate_card_pdf(request.data, request.photo_base64)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="kisan_card.pdf"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")


@app.post("/api/generate-jpg")
def generate_jpg(request: CardGenerateRequest):
    validation = validate_farmer_data(request.data)
    if not validation.valid:
        raise HTTPException(status_code=422, detail={"errors": validation.errors})

    try:
        jpeg_bytes = generate_card_jpeg(request.data, request.photo_base64)
        return Response(
            content=jpeg_bytes,
            media_type="image/jpeg",
            headers={"Content-Disposition": 'attachment; filename="kisan_card.jpg"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"JPG generation failed: {exc}")


@app.post("/api/upload-photo")
async def upload_photo(file: UploadFile = File(...)):
    allowed = ("image/jpeg", "image/png", "image/jpg", "image/webp")
    if file.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Upload JPEG or PNG image")

    try:
        from PIL import Image
        from utils.photo_utils import cover_crop_square, PHOTO_PX
        raw = await file.read()
        img = cover_crop_square(Image.open(io.BytesIO(raw)).convert("RGB"), PHOTO_PX)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return {"photo_base64": b64}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image: {exc}")


def _resolve_web_dir() -> str | None:
    env = os.environ.get("KISAN_WEB_DIR")
    if env and os.path.isdir(env):
        return env
    parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    web = os.path.join(parent, "web")
    if os.path.isdir(web):
        return web
    return None


_web_dir = _resolve_web_dir()
if _web_dir:
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=_web_dir, html=True), name="web")
