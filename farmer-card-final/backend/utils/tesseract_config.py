from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

_CONFIGURED = False
_TESSERACT_EXE: Path | None = None

BACKEND_ROOT = Path(__file__).resolve().parent.parent
LOCAL_TESSDATA = BACKEND_ROOT / "local_tessdata"

WINDOWS_PATHS = [
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    BACKEND_ROOT / "tesseract" / "tesseract.exe",
]

TESSDATA_URLS = {
    "eng": "https://github.com/tesseract-ocr/tessdata/raw/main/eng.traineddata",
    "hin": "https://github.com/tesseract-ocr/tessdata/raw/main/hin.traineddata",
}


def find_tesseract_executable() -> Path | None:
    env_cmd = os.environ.get("TESSERACT_CMD") or os.environ.get("TESSERACT_PATH")
    if env_cmd:
        p = Path(env_cmd)
        if p.is_file():
            return p

    found = shutil.which("tesseract")
    if found:
        return Path(found)

    for candidate in WINDOWS_PATHS:
        if candidate.is_file():
            return candidate
    return None


def get_system_tessdata_dir(tesseract_exe: Path) -> Path:
    return tesseract_exe.parent / "tessdata"


def _add_tesseract_to_path(tesseract_exe: Path) -> None:
    """Windows: Tesseract DLLs must be on PATH for pytesseract."""
    tess_dir = str(tesseract_exe.parent)
    current = os.environ.get("PATH", "")
    if tess_dir.lower() not in current.lower():
        os.environ["PATH"] = f"{tess_dir};{current}"


def _download_traineddata(lang: str, target_dir: Path) -> bool:
    target = target_dir / f"{lang}.traineddata"
    if target.exists() and target.stat().st_size > 1000:
        return True
    try:
        import urllib.request

        target_dir.mkdir(parents=True, exist_ok=True)
        url = TESSDATA_URLS[lang]
        urllib.request.urlretrieve(url, target)
        return target.exists() and target.stat().st_size > 1000
    except Exception:
        return False


def ensure_tessdata(tesseract_exe: Path) -> Path:
    """Prefer system tessdata; fall back to local copy/download."""
    system_tess = get_system_tessdata_dir(tesseract_exe)
    if (system_tess / "eng.traineddata").exists():
        return system_tess

    LOCAL_TESSDATA.mkdir(parents=True, exist_ok=True)
    for lang in ("eng", "hin"):
        local_file = LOCAL_TESSDATA / f"{lang}.traineddata"
        if local_file.exists():
            continue
        system_file = system_tess / f"{lang}.traineddata"
        if system_file.exists():
            try:
                shutil.copy2(system_file, local_file)
                continue
            except Exception:
                pass
        _download_traineddata(lang, LOCAL_TESSDATA)

    if (LOCAL_TESSDATA / "eng.traineddata").exists():
        return LOCAL_TESSDATA
    return system_tess


def configure_tesseract() -> tuple[bool, str | None]:
    """Configure pytesseract. Returns (ok, error_message)."""
    global _CONFIGURED, _TESSERACT_EXE

    try:
        import pytesseract
    except ImportError:
        return False, "pytesseract not installed"

    if _CONFIGURED and _TESSERACT_EXE:
        try:
            pytesseract.pytesseract.tesseract_cmd = str(_TESSERACT_EXE)
            pytesseract.get_tesseract_version()
            return True, None
        except Exception:
            _CONFIGURED = False

    exe = find_tesseract_executable()
    if not exe:
        return False, (
            "Tesseract OCR not found. Install UB-Mannheim Tesseract from "
            "https://github.com/UB-Mannheim/tesseract/wiki"
        )

    _add_tesseract_to_path(exe)
    tessdata = ensure_tessdata(exe)
    os.environ["TESSDATA_PREFIX"] = str(tessdata)
    pytesseract.pytesseract.tesseract_cmd = str(exe)

    try:
        pytesseract.get_tesseract_version()
        _TESSERACT_EXE = exe
        _CONFIGURED = True
        return True, None
    except Exception as exc:
        _CONFIGURED = False
        return False, str(exc)


def get_ocr_languages() -> str:
    prefix = Path(os.environ.get("TESSDATA_PREFIX", LOCAL_TESSDATA))
    langs: list[str] = []
    for lang in ("eng", "hin"):
        if (prefix / f"{lang}.traineddata").exists():
            langs.append(lang)
    return "+".join(langs) if langs else "eng"


def tesseract_version() -> str | None:
    exe = find_tesseract_executable()
    if not exe:
        return None
    try:
        result = subprocess.run(
            [str(exe), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            env=os.environ.copy(),
        )
        return (result.stdout or result.stderr or "").strip().split("\n")[0]
    except Exception:
        return None
