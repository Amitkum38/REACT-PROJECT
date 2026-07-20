"""Format extracted values for AgriStack Kisan Card display."""
from __future__ import annotations

import re


ADDRESS_JUNK_RE = re.compile(
    r"(?:^|\b)(?:farmer\s*type|type\s*of\s*farmer|owner|tenant|lessee|"
    r"share\s*cropper|gender|mobile|aadhar|aadhaar|caste|category|obc|general|sc|st)\b",
    re.I,
)

ADDRESS_FIELD_LINE_RE = re.compile(
    r"^(?:farmer\s*type|gender|mobile|aadhar|aadhaar|state|district|village|"
    r"sub\s*dist|farmer\s*id|date\s*of\s*birth|dob|name|c/o|caste)\s*:?\s*",
    re.I,
)


def _strip_junk(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s.strip(" ,;:-|")


PLACEHOLDER_VALUES = frozenset({
    "identifier", "number", "local language", "in english", "in hindi",
    "farmer photograph", "photograph", "name", "address", "gender", "mobile",
    "aadhar", "aadhaar", "dob", "farmer id", "enrollment number",
    "farmer type", "owner", "mera kisan", "agristack", "id",
    "bank branch code", "branch code", "ifsc code", "bank name",
    # Farmer Type / category tokens often appear on the next line after "Name"
    "type", "tenant", "lessee", "marginal", "small", "large", "big",
    "share cropper", "sharecropper",
})

INVALID_NAME_RE = re.compile(
    r"\b(bank|branch\s*code|ifsc|account\s*no|enrollment\s*number|"
    r"additional\s*details|farmer\s*type|identifier)\b",
    re.I,
)


def is_placeholder_value(value: str, field: str = "") -> bool:
    """AgriStack card exports use placeholders like 'Identifier' instead of real data."""
    s = (value or "").strip()
    if not s or s in ("—", "-", "–", ",", "NA", "N/A"):
        return True
    if re.match(r"^[\u2013\u2014\uFFFD�_\s-]+$", s):
        return True
    low = re.sub(r"\s+", " ", s).strip().lower()
    if low in PLACEHOLDER_VALUES:
        return True
    if field in ("name", "father_name") and low in (
        "identifier", "number", "type", "owner", "tenant", "lessee",
        "marginal", "small", "large", "big",
    ):
        return True
    if field == "farmer_id" and low in ("number", "id", "identifier", "enrollment"):
        return True
    if field == "father_name" and (low.startswith(",") or low in ("dob", "gender")):
        return True
    return False


def is_valid_address(value: str) -> bool:
    """True when text looks like a real postal address, not a form field value."""
    s = (value or "").strip()
    if not s or len(s) < 10:
        return False
    if ADDRESS_JUNK_RE.search(s):
        return False
    if re.match(r"^(?:owner|tenant|lessee|male|female)\s*$", s, re.I):
        return False
    if ADDRESS_FIELD_LINE_RE.match(s):
        return False
    if re.search(r"\b(gram|post|village|pin|pradesh|nagar|tehsil|district|road|street|ward)\b", s, re.I):
        return True
    if re.match(r"^\d+\s*,", s):
        return True
    if re.search(r"\b\d{6}\b", s):
        return True
    if s.count(",") >= 2 and len(s) >= 20:
        return True
    return False


def format_field_value(value: str) -> str:
    """Clean a single field value for card printing."""
    s = _strip_junk(value)
    if not s or s.lower() in ("—", "-", "na", "n/a", "nil", "none", ","):
        return "—"
    if is_placeholder_value(s):
        return "—"
    return s


def format_name(value: str) -> str:
    if is_placeholder_value(value, "name"):
        return "—"
    s = format_field_value(value)
    if INVALID_NAME_RE.search(s):
        return "—"
    return s


def format_co(value: str) -> str:
    s = _strip_junk(value)
    if not s or s == ",":
        return "—"
    return s


def format_aadhaar(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    return digits if len(digits) == 12 else format_field_value(value)


def normalize_dob(value: str) -> str:
    """Normalize date of birth to DD/MM/YYYY."""
    s = (value or "").strip()
    if not s:
        return ""

    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})$", s)
    if m:
        day, month, yr = int(m.group(1)), int(m.group(2)), m.group(3)
        if len(yr) == 2:
            yr = f"19{yr}" if int(yr) > 30 else f"20{yr}"
        if 1 <= day <= 31 and 1 <= month <= 12 and len(yr) == 4:
            return f"{day:02d}/{month:02d}/{yr}"
        return ""

    m = re.match(r"^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})$", s)
    if m:
        yr, month, day = m.group(1), int(m.group(2)), int(m.group(3))
        if 1 <= day <= 31 and 1 <= month <= 12:
            return f"{day:02d}/{month:02d}/{yr}"
        return ""

    return ""


def format_dob(value: str) -> str:
    normalized = normalize_dob(value)
    if normalized:
        return normalized
    s = _strip_junk(value)
    return s if s else "—"


def format_address(value: str) -> str:
    """Light cleanup — keeps card-style spacing (e.g. '226 ,Gram')."""
    s = (value or "").strip()
    if not s:
        return "—"
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r",\s*,+", ", ", s)
    return s.strip()


def format_address_display(value: str) -> str:
    """Keep address spacing as on original AgriStack card."""
    s = (value or "").strip()
    if not s:
        return "—"
    return s


def build_card_address(address: str, village: str = "", sub_district: str = "", state: str = "") -> str:
    """Full address for card back — complete partial state names."""
    addr = format_address_display(address)
    if addr == "—":
        parts = [p for p in (village, sub_district, format_state(state)) if p]
        addr = format_address_display(", ".join(parts))
    if addr == "—":
        return "—"
    full_state = format_state(state) if state else ""
    if full_state:
        up = addr.upper()
        fs = full_state.upper()
        if fs not in up:
            if re.search(r"UTTAR\s*AMBEDK", up, re.I):
                addr = re.sub(r"UTTAR\s*AMBEDK\w*", full_state, addr, flags=re.I)
            elif "PRADESH" not in up and fs.endswith("PRADESH"):
                addr = f"{addr}, {full_state}"
    return addr


def is_valid_area(value: str) -> bool:
    """AgriStack area is hectare decimal (e.g. 0.001000)."""
    s = (value or "").strip().rstrip(",")
    if not s:
        return False
    s = re.sub(r"\s+", "", s)
    if re.search(r"[a-zA-Z\u0900-\u097F]", s.replace("ha", "").replace("hectare", "")):
        return False
    m = re.match(r"^(\d+)\.(\d+)$", s)
    if not m:
        return False
    # Plain integers like 353/1679 are survey numbers, not area
    if m.group(1) != "0" and float(s) > 50:
        return False
    return True


def parse_area_value(value: str) -> str:
    """Extract decimal hectare from raw cell/text."""
    s = re.sub(r"\s+", "", (value or "").strip().rstrip(","))
    m = re.search(r"(\d+\.\d+)", s)
    if m and is_valid_area(m.group(1)):
        return m.group(1)
    return ""


def format_area(value: str) -> str:
    """Format hectare area like AgriStack card (0.001000,)."""
    s = (value or "").strip().rstrip(",")
    if not s or not is_valid_area(s):
        return ""
    m = re.match(r"^(\d+)\.(\d+)$", s)
    if m:
        frac = (m.group(2) + "000000")[:6]
        return f"{m.group(1)}.{frac},"
    return f"{s}," if s else ""


def dedupe_values(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for v in values:
        v = (v or "").strip()
        if v and v not in seen:
            seen.add(v)
            out.append(v)
    return out


def format_state(value: str) -> str:
    s = _strip_junk(value)
    if not s:
        return ""
    up = re.sub(r"\s+", " ", s).upper()
    if up in ("NAGAR", "AMBEDKAR"):
        return ""
    if up.startswith("UTTAR") or "PRADESH" in up or "AMBEDK" in up:
        return "UTTAR PRADESH"
    if s.isascii() and len(s) > 3:
        return s.upper()
    return s


_SURVEY_JUNK_RE = re.compile(r"\s+1679\b")
_BOX_CHARS_RE = re.compile(r"[\uFFFD□\u25A1\u2610\u2611]+")


def format_survey_no_display(value: str) -> str:
    """Survey No — main digits only (958/2 117 → 958, 441 कम0 → 441)."""
    s = (value or "").strip()
    if not s:
        return ""
    s = _BOX_CHARS_RE.sub("", s)
    s = _SURVEY_JUNK_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return ""
    if "/" in s:
        s = s.split("/")[0].strip()
    m = re.match(r"^(\d+)", s)
    return m.group(1) if m else s
