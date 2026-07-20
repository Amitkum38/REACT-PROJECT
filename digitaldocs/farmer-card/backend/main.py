from __future__ import annotations

import io
import base64
import os
from fastapi import FastAPI, File, UploadFile, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse

from models.schemas import (
    FarmerData,
    ExtractionResult,
    CardGenerateRequest,
    ValidationResult,
    DownloadCreateRequest,
    AuthLoginRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from services.pdf_extractor import extract_embedded_text
from services.ocr_service import ocr_pdf, is_tesseract_available
from services.photo_extractor import extract_farmer_photo
from services.field_parser import parse_fields_from_text, get_missing_fields
from services.card_generator import generate_card_pdf, generate_preview_images, generate_card_jpeg
from services.agristack_parser import parse_agristack, merge_agristack
from services.land_table_parser import extract_land_parcels, merge_parcels_into_fields
from services import download_store, user_store, extract_jobs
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
    download_store.init_db()
    user_store.init_db()


def _bearer_token(authorization: str | None = Header(default=None)) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return authorization.strip()


def require_session(authorization: str | None = Header(default=None)) -> dict:
    token = _bearer_token(authorization)
    session = user_store.get_session(token)
    if not session:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return session


def require_master(session: dict = Depends(require_session)) -> dict:
    if session.get("role") != "master":
        raise HTTPException(status_code=403, detail="Master access required")
    return session


@app.post("/api/auth/login")
def auth_login(body: AuthLoginRequest):
    session = user_store.authenticate(body.userId, body.password)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid user ID or password.")
    return {"ok": True, "session": session}


@app.get("/api/auth/session")
def auth_session(session: dict = Depends(require_session)):
    return {"ok": True, "session": session}


@app.post("/api/auth/logout")
def auth_logout(authorization: str | None = Header(default=None)):
    user_store.logout(_bearer_token(authorization))
    return {"ok": True}


@app.get("/api/users")
def list_users(_master: dict = Depends(require_master)):
    return {"users": user_store.list_users()}


@app.post("/api/users")
def create_user(body: UserCreateRequest, _master: dict = Depends(require_master)):
    try:
        user = user_store.create_user(body.userId, body.password, body.name)
        return {"ok": True, "user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.patch("/api/users/{user_id}")
def update_user(user_id: str, body: UserUpdateRequest, _master: dict = Depends(require_master)):
    try:
        user = user_store.update_user(user_id, body.password, body.name)
        return {"ok": True, "user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/users/{user_id}")
def delete_user(user_id: str, _master: dict = Depends(require_master)):
    try:
        user_store.delete_user(user_id)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/health")
@app.head("/api/health")
def health_check():
    ocr_ok = is_tesseract_available()
    return {
        "status": "ok",
        "ocr_available": ocr_ok,
        "tesseract_version": tesseract_version() if ocr_ok else None,
        "service": "Mera Kisan Card Generator",
        "auth": True,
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

    return _build_extraction_result(pdf_bytes)


@app.post("/api/extract/start")
async def extract_start(file: UploadFile = File(...)):
    """Start PDF extract in background (avoids Render request timeouts)."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a Farmer Registry PDF file")

    try:
        pdf_bytes = await file.read()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {exc}")

    if len(pdf_bytes) < 100:
        raise HTTPException(status_code=400, detail="PDF file is empty or corrupted")

    job_id = extract_jobs.create_job()

    def worker():
        extract_jobs.update_job(job_id, progress=25, message="Parsing PDF text…")
        result = _build_extraction_result(pdf_bytes, job_id=job_id)
        return result.model_dump()

    extract_jobs.run_in_background(job_id, worker)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/extract/jobs/{job_id}")
def extract_job_status(job_id: str):
    job = extract_jobs.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Extract job not found")
    return job


def _build_extraction_result(pdf_bytes: bytes, job_id: str | None = None) -> ExtractionResult:
    import os

    def progress(value: int, message: str) -> None:
        if job_id:
            extract_jobs.update_job(job_id, progress=value, message=message, status="running")

    # Cloud defaults: fast text path, OCR off unless explicitly enabled
    fast = os.environ.get("FAST_EXTRACT", "1").strip() not in ("0", "false", "False")
    enable_ocr = os.environ.get("ENABLE_OCR", "0").strip() in ("1", "true", "True")

    warnings: list[str] = []
    extraction_method = "embedded_text_fast" if fast else "embedded_text"
    progress(20, "Reading PDF text…")

    # Step 1: embedded text + AgriStack-specific parser (priority)
    text = extract_embedded_text(pdf_bytes, fast=fast)
    progress(40, "Parsing farmer fields…")
    agri = parse_agristack(pdf_bytes, text, fast=fast)
    parsed = parse_fields_from_text(text)
    parsed = merge_agristack(parsed, agri)
    missing = get_missing_fields(parsed)

    # Step 2: OCR only when enabled (slow on Render free)
    ocr_text = ""
    need_land_ocr = False
    if enable_ocr and not fast:
        pre_parcels = extract_land_parcels(pdf_bytes, text, fast=False)
        need_land_ocr = bool(pre_parcels) and not any(p.area for p in pre_parcels)

    if enable_ocr and (missing or need_land_ocr):
        progress(50, "Running OCR…")
        ok, ocr_err = configure_tesseract()
        if not ok and ocr_err:
            warnings.append(ocr_err)
        ocr_text, ocr_warnings = ocr_pdf(pdf_bytes)
        warnings.extend(w for w in ocr_warnings if w not in warnings)

        if ocr_text:
            extraction_method = "ocr" if not text.strip() else "embedded_text+ocr"
            combined = f"{text}\n\n{ocr_text}" if text.strip() else ocr_text
            merged = parse_fields_from_text(combined)
            merged = merge_agristack(merged, parse_agristack(pdf_bytes, combined, fast=fast))
            parsed = merge_agristack(parsed, merged)
            missing = get_missing_fields(parsed)
        elif not text.strip():
            warnings.append("Could not extract text. Please enter details manually.")
    elif missing and not enable_ocr:
        warnings.append("Some fields missing — fill manually (fast mode). Turn on OCR later if needed.")

    # Photo extraction (fast = embedded images only)
    progress(70, "Extracting photo…")
    photo_base64 = None
    try:
        photo_base64 = extract_farmer_photo(pdf_bytes, fast=fast)
        if not photo_base64:
            warnings.append("Farmer photo not detected. You may upload a photo manually.")
    except Exception as exc:
        warnings.append(f"Photo extraction failed: {exc}")

    # Land table from PDF (once; fast = text-only)
    progress(85, "Reading land details…")
    combined_text = text
    if ocr_text:
        combined_text = f"{text}\n\n{ocr_text}" if text.strip() else ocr_text
    parcels = extract_land_parcels(pdf_bytes, combined_text, fast=fast)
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

    if ocr_text:
        warnings = [
            w for w in warnings
            if "tesseract" not in w.lower() and "ocr engine" not in w.lower()
        ]

    progress(95, "Finishing…")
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
        from utils.photo_utils import cover_crop, PHOTO_W_PX, PHOTO_H_PX
        raw = await file.read()
        img = cover_crop(Image.open(io.BytesIO(raw)).convert("RGB"), PHOTO_W_PX, PHOTO_H_PX)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return {"photo_base64": b64}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image: {exc}")


@app.post("/api/downloads")
def create_download(request: DownloadCreateRequest):
    user_id = (request.user_id or "").strip()
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    fmt = (request.format or "pdf").strip().lower()
    if fmt not in ("pdf", "jpg", "print"):
        raise HTTPException(status_code=400, detail="format must be pdf, jpg, or print")

    try:
        record = download_store.save_download(
            user_id=user_id,
            format=fmt,
            farmer_data=request.data.model_dump(),
            photo_base64=request.photo_base64,
            scheme=request.scheme or "mera-kisan",
        )
        return record
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save download: {exc}")


@app.get("/api/downloads")
def list_user_downloads(user_id: str, date: str | None = None, limit: int = 200):
    if not (user_id or "").strip():
        raise HTTPException(status_code=400, detail="user_id is required")
    return {
        "items": download_store.list_downloads(
            user_id.strip(),
            day=date,
            limit=max(1, min(limit, 500)),
            include_payload=False,
        )
    }


@app.get("/api/downloads/stats/today")
def downloads_today(user_id: str):
    if not (user_id or "").strip():
        raise HTTPException(status_code=400, detail="user_id is required")
    return download_store.today_stats(user_id.strip())


@app.get("/api/downloads/stats/daily")
def downloads_daily(user_id: str, days: int = 7):
    if not (user_id or "").strip():
        raise HTTPException(status_code=400, detail="user_id is required")
    return {"days": download_store.daily_summary(user_id.strip(), days=days)}


@app.get("/api/downloads/{record_id}")
def get_download_record(record_id: str):
    record = download_store.get_download(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Download record not found")
    return record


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
