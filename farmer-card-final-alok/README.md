# Mera Kisan Card Generator

Desktop application to convert **Farmer Registry PDFs** into printable **Kisan Cards**.

## Stack

| Layer | Technology |
|-------|------------|
| Desktop shell | Electron.js |
| UI | React + TailwindCSS + Vite |
| API | Python FastAPI |
| PDF parsing | PyMuPDF, pdfplumber |
| OCR (local) | Tesseract via pytesseract |
| Image processing | Pillow, OpenCV |
| Card output | ReportLab |

## Features

- PDF upload with drag & drop
- Automatic field extraction (embedded text → OCR fallback → manual edit)
- Farmer photo detection, crop, and resize
- Live front/back card preview
- Auto-save form state to localStorage
- Validation before export
- Print and export PDF
- Windows EXE build via electron-builder

## Project Structure

```
Farmer Card/
├── backend/                 # FastAPI Python backend
│   ├── main.py              # API routes
│   ├── models/schemas.py    # Pydantic models
│   ├── services/
│   │   ├── pdf_extractor.py
│   │   ├── ocr_service.py
│   │   ├── photo_extractor.py
│   │   ├── field_parser.py
│   │   └── card_generator.py
│   └── utils/validation.py
├── frontend/                # React + Tailwind UI
│   └── src/
│       ├── App.jsx
│       ├── components/
│       ├── hooks/useAutoSave.js
│       └── services/api.js
├── electron/                # Electron main process
│   ├── main.js
│   ├── preload.js
│   └── backend-manager.js
├── scripts/                 # Windows helper scripts
└── package.json             # Root Electron + build config
```

## Prerequisites

- **Node.js** 18+
- **Python** 3.10+
- **Tesseract OCR** (optional, for scanned PDFs)
  - Windows: [UB-Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)
  - Add Tesseract to PATH or set `TESSDATA_PREFIX`

## Quick Start (Windows)

```bat
scripts\setup.bat
scripts\start-dev.bat
```

Or manually:

```bat
npm run install:all
npm run dev
```

This starts:
1. FastAPI on `http://127.0.0.1:8000`
2. Vite dev server on `http://localhost:5173`
3. Electron desktop window

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health + OCR status |
| POST | `/api/extract` | Upload PDF → extract fields + photo |
| POST | `/api/validate` | Validate farmer data |
| POST | `/api/preview` | Generate preview PNGs (base64) |
| POST | `/api/generate-pdf` | Export printable card PDF |
| POST | `/api/upload-photo` | Manual photo upload |

## OCR Strategy

1. Extract embedded PDF text (PyMuPDF + pdfplumber)
2. Parse fields with regex patterns (English + Hindi labels)
3. If fields missing → run local Tesseract OCR
4. If OCR fails → user edits form manually

## Build Windows EXE

```bat
scripts\build-win.bat
```

Output: `release/Mera Kisan Card Generator Setup x.x.x.exe`

> **Note:** Packaged builds require Python on the target machine unless you bundle a portable Python runtime in `backend/python/`.

## Card Design

Cards are generated at CR80 size (85.6 × 53.98 mm) with:
- Green government-style header (Hindi + English)
- Farmer photo frame
- Front: identity fields
- Back: land/enrollment details + QR placeholder

## License

MIT
