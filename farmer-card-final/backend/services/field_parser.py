from __future__ import annotations

import re
from typing import Any

# Regex patterns per field (order matters — specific before generic)
FIELD_PATTERNS: list[tuple[str, list[re.Pattern]]] = [
    ("name", [
        re.compile(r"farmer'?s?\s*name\s*in\s*english\s*[:\-|]?\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)", re.I),
        re.compile(r"name\s*in\s*english\s*[:\-|]?\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)", re.I),
        re.compile(r"(?:farmer\s*name|name\s*of\s*(?:the\s*)?farmer)\s*[:\-|]?\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)", re.I),
        re.compile(r"(?:^|\n)\s*name\s*[:\-|]\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)", re.I),
    ]),
    ("dob", [
        re.compile(r"(?:date\s*of\s*birth|d\.?\s*o\.?\s*b\.?|जन्म\s*तिथि|जन्म\s*दिनांक)\s*[:\-|]?\s*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})", re.I),
        re.compile(r"(\d{2}[/\-.]\d{2}[/\-.]\d{4})"),
    ]),
    ("gender", [
        re.compile(r"(?:^|\n)\s*gender\s*[:\-|]?\s*(male|female)\b", re.I),
        re.compile(r"(?:gender|sex|लिंग)\s*[:\-|]?\s*(male|female|other|पुरुष|महिला)", re.I),
    ]),
    ("aadhaar", [
        re.compile(r"(?:aadhaar|aadhar|aadhar\s*no|uid|आधार)\s*(?:no\.?|number|#)?\s*[:\-|]?\s*([\d\s]{12,16})", re.I),
        re.compile(r"\b(\d{4}\s?\d{4}\s?\d{4})\b"),
        re.compile(r"\b(\d{12})\b"),
    ]),
    ("mobile", [
        re.compile(r"(?:mobile|phone|contact|मोबाइल|दूरभाष)\s*(?:no\.?|number|#)?\s*[:\-|]?\s*([6-9]\d{9})", re.I),
        re.compile(r"\b([6-9]\d{9})\b"),
    ]),
    ("father_name", [
        re.compile(r"(?:father\s*/?\s*husband\s*name|care\s*of)\s*[:\-|]?\s*([A-Za-z][A-Za-z\s]{2,60})", re.I),
        re.compile(r"(?:^|\n)\s*c/?o\s*[:\-|]\s*([A-Za-z][A-Za-z\s]{2,60})\s*(?:\n|$)", re.I),
        re.compile(r"(?:father(?:'s)?\s*/\s*husband(?:'s)?\s*name|father(?:'s)?\s*name|husband(?:'s)?\s*name)\s*[:\-|]?\s*([^\n]+)", re.I),
        re.compile(r"(?:s/o|d/o|w/o|son\s*of|daughter\s*of|wife\s*of)\s*[:\-|]?\s*([^\n]+)", re.I),
        re.compile(r"(?:care\s*of|care\s*of\s*name)\s*[:\-|]?\s*([^\n]+)", re.I),
    ]),
    ("address", [
        re.compile(r"(?:address|residential\s*address|पता|स्थायी\s*पता)\s*[:\-|]?\s*(.+?)(?=\n\s*(?:state|district|village|pin|pincode|$))", re.I | re.S),
    ]),
    ("state", [
        re.compile(r"(?:state|state\s*name|राज्य)\s*[:\-|]?\s*(.+)", re.I),
    ]),
    ("sub_district", [
        re.compile(r"(?:sub[\-\s]*district|tehsil|taluka|तहसील)\s*[:\-|]?\s*(.+)", re.I),
        re.compile(r"(?:district|dist\.?|जिला)\s*[:\-|]?\s*(.+)", re.I),
    ]),
    ("village", [
        re.compile(r"(?:village|gram|गांव|ग्राम|ग्राम\s*नाम)\s*[:\-|]?\s*(.+)", re.I),
    ]),
    ("survey_no", [
        re.compile(r"(?:survey\s*(?:no\.?|number|#)|khasra\s*(?:no\.?|number|#)?|gata\s*(?:no\.?|number)?|khata\s*(?:no\.?|number)?|खसरा|सर्वे\s*नं?\.?|गाटा)\s*[:\-|]?\s*([A-Za-z0-9/,\-\s]+)", re.I),
        re.compile(r"(?:land\s*parcel|plot|field)\s*(?:no\.?|number|#)?\s*[:\-|]?\s*([A-Za-z0-9/,\-\s]+)", re.I),
        re.compile(r"(?:khatoni|खतौनी)\s*[:\-|]?\s*([A-Za-z0-9/,\-\s]+)", re.I),
    ]),
    ("area", [
        re.compile(r"(?:total\s*)?(?:land\s*)?(?:area|holding|cultivable\s*area)\s*(?:\(?(?:in\s*)?(?:ha|hectare|hectares)\)?)?\s*[:\-|]?\s*([\d.]+\s*(?:ha|hectare|hectares?|acres?)?)", re.I),
        re.compile(r"(?:क्षेत्रफल|रकबा|कुल\s*रकबा)\s*(?:\(?(?:हे\.?|हेक्टेयर|ha)\)?)?\s*[:\-|]?\s*([\d.]+\s*(?:ha|हे\.?|हेक्टेयर)?)", re.I),
        re.compile(r"\b([\d.]+\s*(?:ha|hectare|hectares?|हे\.?|हेक्टेयर))\b", re.I),
        re.compile(r"(?:area|क्षेत्रफल)\s*[:\-|]?\s*([\d.]+)\s*(?:ha|हेक्टेयर|हे\.?)?", re.I),
    ]),
    ("farmer_id", [
        re.compile(r"farmer\s*id\s*[:\-|]?\s*(\d{10,12})", re.I),
        re.compile(r"(?:farmer\s*(?:enrollment|registration|registry)\s*(?:no\.?|number|id|#)?)\s*[:\-|]?\s*([A-Z0-9\-/]+)", re.I),
        re.compile(r"(?:enrollment\s*(?:no\.?|number|id)|registration\s*(?:no\.?|number|id)|member\s*id)\s*[:\-|]?\s*([A-Z0-9\-/]+)", re.I),
        re.compile(r"(?:farmer\s*id|unique\s*farmer\s*id|ufid|agristack\s*id)\s*[:\-|]?\s*([A-Z0-9\-/]+)", re.I),
    ]),
]

# Line-based key aliases for table / colon-separated PDFs
KV_ALIASES: dict[str, list[str]] = {
    "name": ["farmer name in english", "name in english", "name of farmer"],
    "dob": ["date of birth", "dob", "जन्म तिथि"],
    "gender": ["gender", "sex", "लिंग"],
    "aadhaar": ["aadhaar", "aadhar", "aadhaar no", "uid", "आधार"],
    "mobile": ["mobile", "mobile no", "phone", "contact", "मोबाइल"],
    "father_name": [
        "father name", "father's name", "husband name", "husband's name",
        "care of", "c/o", "c/o name", "relative name", "guardian name",
        "पिता का नाम", "पति का नाम",
    ],
    "address": ["address", "residential address", "पता"],
    "state": ["state", "state name", "राज्य"],
    "sub_district": ["district", "sub district", "sub-district", "tehsil", "जिला"],
    "village": ["village", "gram", "गांव", "ग्राम"],
    "survey_no": [
        "survey no", "survey number", "survey no.", "khasra no", "khasra number",
        "gata no", "khatoni", "खसरा", "सर्वे नं",
    ],
    "area": ["area", "land area", "total area", "area (ha)", "area in hectare", "क्षेत्रफल", "रकबा"],
    "farmer_id": [
        "farmer enrollment number", "enrollment no", "enrollment number",
        "farmer registration no", "registration number", "farmer id",
        "unique farmer id", "किसान पंजीकरण संख्या",
    ],
}


INVALID_NAME_RE = re.compile(
    r"(as\s*per|aadhaar|aadhar|english|hindi|local\s*language|enter\s|optional|bank|branch\s*code|ifsc|additional|details|farmer\s*registry|certificate|photograph|email|caste|category|identifier|^\s*f\s*$)",
    re.I,
)
INVALID_LOCATION_RE = re.compile(
    r"^(sub|dist|sub\s*dist|/ut|ut|state|district|village|na|n/a|\-|survey\s*no|area)$|"
    r"survey\s*no|^\s*area\s|village\s*survey|sub\s*dist\s*village",
    re.I,
)


def _is_junk_value(value: str) -> bool:
    from services.agristack_parser import JUNK_VALUE_RE
    return bool(JUNK_VALUE_RE.search(value or ""))


def _sanitize_gender(value: str) -> str:
    value = _clean_value(value)
    if not value:
        return ""
    g = value.lower()
    if "caste" in g or "category" in g or "obc" in g or "sc" in g or "st" in g:
        return ""
    if g in ("male", "m", "पुरुष"):
        return "Male"
    if g in ("female", "f", "महिला", "स्त्री"):
        return "Female"
    if g in ("other",):
        return "Other"
    if g in ("male", "female"):
        return g.title()
    return ""


def _sanitize_mobile(value: str) -> str:
    if re.search(r"email|@", value, re.I):
        return ""
    digits = re.sub(r"\D", "", value)
    if re.match(r"^[6-9]\d{9}$", digits):
        return digits
    return ""


def _sanitize_farmer_id(value: str) -> str:
    value = _clean_value(value)
    if re.search(r"photograph|photo|graph|local\s*language", value, re.I):
        return ""
    if value.lower() in ("number", "no", "id", "enrollment", "registration", "na", "n/a"):
        return ""
    m = re.search(r"(\d{10,12})", value)
    if m:
        return m.group(1)
    return value if re.match(r"^[A-Z0-9\-/]{6,}$", value, re.I) else ""


def _clean_value(value: str) -> str:
    value = value.strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[\n\r\t]+", " ", value)
    value = re.sub(r"\s*[:\-|]\s*$", "", value)
    return value.strip(" :,-|")


def _sanitize_name(value: str) -> str:
    from utils.text_format import is_placeholder_value
    from services.agristack_parser import _validate_field

    value = _clean_value(value)
    validated = _validate_field("name", value)
    if validated:
        return validated
    if not value or len(value) < 3:
        return ""
    if is_placeholder_value(value, "name"):
        return ""
    if INVALID_NAME_RE.search(value):
        return ""
    if re.match(r"^(name|farmer)\s", value, re.I):
        value = re.sub(r"^(name|farmer)\s+", "", value, flags=re.I).strip()
    if re.search(r"\d{4,}", value):
        return ""
    return value


def _sanitize_father_name(value: str) -> str:
    value = _clean_value(value)
    value = value.lstrip(" ,;:-").strip()
    if not value or value in (",", "—", "-"):
        return ""
    value = _sanitize_name(value)
    if not value:
        return ""
    if value.lower() in ("dob", "gender", "male", "female", "mobile", "aadhar", "aadhaar", "name", "address"):
        return ""
    if re.match(r"^\d", value):
        return ""
    return value


def _sanitize_location(value: str) -> str:
    value = _clean_value(value)
    if not value or "|" in value:
        return ""
    if INVALID_LOCATION_RE.search(value):
        return ""
    if re.search(r"survey|area|district\s*\||sub\s*dist", value, re.I):
        return ""
    if len(value) < 2:
        return ""
    return value


def _sanitize_area(value: str) -> str:
    from utils.text_format import dedupe_values, format_area, is_valid_area
    parts = [p.strip().rstrip(",") for p in re.split(r",\s*", _clean_value(value)) if p.strip()]
    valid = []
    for p in parts:
        if is_valid_area(p):
            valid.append(format_area(p))
    valid = dedupe_values(valid)
    return ", ".join(valid)


def _sanitize_survey(value: str) -> str:
    value = _clean_value(value)
    if not value or "|" in value:
        return ""
    if re.search(r"\barea\b|\bsurvey\b|\bstate\b|\bvillage\b|\bdistrict\b", value, re.I):
        if value.count(" ") >= 2:
            return ""
    if re.search(r"area|state|district|village|pradesh", value, re.I) and not re.search(r"[/\d]", value):
        return ""
    if re.match(r"^\d{1,2}/\d{1,2}/\d{2,4}", value):
        return ""
    return value


def _sanitize_address(value: str) -> str:
    from utils.text_format import format_address_display, is_valid_address
    value = _clean_value(value)
    if not value:
        return ""
    if re.search(r"farmer\s*bank|additional\s*details|local\s*language|farmer\s*type", value, re.I):
        return ""
    if not is_valid_address(value):
        return ""
    formatted = format_address_display(value)
    return "" if formatted == "—" else formatted


def _trim_field_value(value: str, stop_words: list[str] | None = None) -> str:
    value = _clean_value(value)
    if not value:
        return value
    stop_pattern = r"(?i)(?:\s+(?:" + "|".join(stop_words or []) + r")\s*[:\-|]|$)"
    if stop_words:
        m = re.search(stop_pattern, value)
        if m:
            value = value[: m.start()].strip()
    return value


def _merge_parsed(base: dict[str, str], extra: dict[str, str]) -> dict[str, str]:
    for key, value in extra.items():
        if value and not base.get(key):
            base[key] = value
    return base


def _normalize_label(label: str) -> str:
    return re.sub(r"[^a-z0-9\s/]", "", label.lower()).strip()


def _match_field_from_label(norm: str) -> str | None:
    """Match label to field using longest alias first to avoid false positives."""
    best_field = None
    best_len = 0
    for field, aliases in KV_ALIASES.items():
        for alias in sorted(aliases, key=len, reverse=True):
            alias_norm = _normalize_label(alias)
            if not alias_norm:
                continue
            if norm == alias_norm or norm.endswith(alias_norm) or norm.startswith(alias_norm + " "):
                if len(alias_norm) > best_len:
                    best_field = field
                    best_len = len(alias_norm)
            elif len(alias_norm) >= 5 and alias_norm in norm:
                if len(alias_norm) > best_len:
                    best_field = field
                    best_len = len(alias_norm)
    return best_field


def _parse_key_value_lines(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    if not text:
        return result

    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = raw_line.strip()
        if not line or len(line) < 3:
            continue

        # "Label: Value" — colon only (pipe breaks table rows)
        if ":" in line:
            parts = line.split(":", 1)
            if len(parts) == 2:
                label, raw_value = parts[0].strip(), parts[1].strip()
                norm = _normalize_label(label)
                field = _match_field_from_label(norm)
                if field == "father_name" and re.match(r"^,\s*[A-Za-z]", raw_value):
                    continue
                value = _clean_value(raw_value)
                if field and value and not result.get(field):
                    if not _is_junk_value(value):
                        result[field] = value
        else:
            # Two-column without separator — last token block heuristic
            match = re.match(r"^(.{3,40}?)\s{2,}(.+)$", line)
            if match:
                label, value = match.group(1).strip(), _clean_value(match.group(2))
                norm = _normalize_label(label)
                field = _match_field_from_label(norm)
                if field and value and not result.get(field):
                    result[field] = value

    return result


def parse_fields_from_text(text: str) -> dict[str, str]:
    result: dict[str, str] = {key: "" for key, _ in FIELD_PATTERNS}
    if not text:
        return result

    normalized = text.replace("\r\n", "\n")

    # Key-value lines first (works well for registry tables)
    kv = _parse_key_value_lines(normalized)
    for key, value in kv.items():
        if value:
            result[key] = value

    for field, patterns in FIELD_PATTERNS:
        if result.get(field):
            continue
        for pattern in patterns:
            match = pattern.search(normalized)
            if match:
                value = _clean_value(match.group(1))
                if value and len(value) > 1:
                    result[field] = value
                    break

    if not result["name"]:
        from services.agristack_parser import _extract_proper_names
        tmp: dict[str, str] = {}
        _extract_proper_names(normalized, tmp)
        if tmp.get("name"):
            result["name"] = tmp["name"]
        else:
            lines = [ln.strip() for ln in normalized.split("\n") if ln.strip()]
            for i, line in enumerate(lines[:30]):
                if re.match(r"^name\s*:?\s*$", line, re.I) and i + 1 < len(lines):
                    for j in range(i + 1, min(i + 4, len(lines))):
                        candidate = _sanitize_name(lines[j].lstrip(",").strip())
                        if candidate:
                            result["name"] = candidate
                            break
                    if result["name"]:
                        break
                if re.search(r"(registry|government|agristack|agri\s*card|bank|details)", line, re.I):
                    continue
                m = re.match(r"^name\s*[:\-]\s*(.+)$", line, re.I)
                if m:
                    candidate = _sanitize_name(m.group(1))
                    if candidate:
                        result["name"] = candidate
                        break

    if not result["father_name"]:
        for line in normalized.split("\n"):
            if re.match(r"^c/o\s*[:\-]\s*$", line, re.I):
                continue
            m = re.search(
                r"(?:father\s*/?\s*husband\s*name|care\s*of)\s*[:\-]\s*([A-Za-z][A-Za-z\s]{2,60})",
                line,
                re.I,
            )
            if m:
                val = _sanitize_father_name(_trim_field_value(m.group(1), ["dob", "gender", "mobile"]))
                if val:
                    result["father_name"] = val
                    break
            if re.match(r"^c/o\s*[:\-]\s*([A-Za-z].+)$", line, re.I):
                raw = re.sub(r"^c/o\s*[:\-]\s*", "", line, flags=re.I).strip()
                if re.match(r"^,\s*[A-Za-z]", raw):
                    continue
                val = _sanitize_father_name(_trim_field_value(raw, ["dob", "gender", "mobile"]))
                if val:
                    result["father_name"] = val
                    break

    if not result["survey_no"]:
        nums = re.findall(r"\b(\d{1,5}/\d{1,5}(?:\s+\d+)?(?:/\d+)?)\b", normalized)
        if not nums:
            nums = re.findall(r"\b(\d{3,4})\b", normalized)
        if nums:
            unique = []
            for n in nums:
                n = n.strip()
                if _sanitize_survey(n):
                    unique.append(n)
            if unique:
                result["survey_no"] = ", ".join(dict.fromkeys(unique[:12]))

    if not result["area"]:
        areas = re.findall(
            r"\b(\d+\.\d+)\s*(?:ha|hectare|hectares?|हे\.?|हेक्टेयर)?\b",
            normalized,
            re.I,
        )
        if not areas:
            areas = re.findall(r"(?:area|क्षेत्रफल|रकबा)\s*[:\-|]?\s*(\d+\.\d+)", normalized, re.I)
        if areas:
            from utils.text_format import format_area
            result["area"] = format_area(areas[0])

    if not result["farmer_id"]:
        m = re.search(r"farmer\s*id\s*[:\-|]?\s*(\d{10,12})", normalized, re.I)
        if m:
            result["farmer_id"] = m.group(1)
        else:
            ids = re.findall(
                r"(?:enrollment|registration|farmer\s*id)\s*[:\-|]?\s*([A-Z0-9\-/]{6,})",
                normalized,
                re.I,
            )
            for candidate in ids:
                cand = str(candidate).strip()
                if re.match(r"^\d{12}$", cand) or re.match(r"^[6-9]\d{9}$", cand):
                    continue
                result["farmer_id"] = cand
                break

    if result["gender"]:
        result["gender"] = _sanitize_gender(result["gender"])

    if result["survey_no"]:
        result["survey_no"] = re.sub(r"\s{2,}", " ", result["survey_no"]).strip(" ,;")

    # Sanitize extracted values
    result["name"] = _sanitize_name(result.get("name", ""))
    result["father_name"] = _sanitize_father_name(result.get("father_name", ""))
    result["gender"] = _sanitize_gender(result.get("gender", ""))
    result["mobile"] = _sanitize_mobile(result.get("mobile", ""))
    result["farmer_id"] = _sanitize_farmer_id(result.get("farmer_id", ""))
    result["address"] = _sanitize_address(result.get("address", ""))
    result["state"] = _sanitize_location(result.get("state", ""))
    result["sub_district"] = _sanitize_location(result.get("sub_district", ""))
    result["village"] = _sanitize_location(result.get("village", ""))
    result["survey_no"] = _sanitize_survey(result.get("survey_no", ""))
    result["area"] = _sanitize_area(result.get("area", ""))

    if result["aadhaar"]:
        digits = re.sub(r"\D", "", result["aadhaar"])
        if len(digits) == 12:
            result["aadhaar"] = digits  # AgriStack card shows without spaces

    if result["dob"]:
        from utils.text_format import normalize_dob
        normalized = normalize_dob(result["dob"])
        if normalized:
            result["dob"] = normalized

    return result


def get_missing_fields(data: dict[str, Any]) -> list[str]:
    important = [
        "name", "dob", "gender", "aadhaar", "mobile", "father_name",
        "address", "state", "sub_district", "village", "survey_no",
        "area", "farmer_id",
    ]
    return [f for f in important if not str(data.get(f, "")).strip()]
