"""
AgriStack Farmer Registry PDF parser.
Handles exact field labels and rejects instruction/placeholder text.
"""
from __future__ import annotations
import io
import re
import pdfplumber
from typing import Any

# Exact label (normalized) -> field name. None = skip this label.
EXACT_LABEL_MAP: dict[str, str | None] = {
    "farmers name in english": "name",
    "farmer name in english": "name",
    "name in english": "name",
    "farmers name": "name",
    "farmer name": "name",
    "name": "name",
    "farmers name in local language": None,
    "farmer name in local language": None,
    "name in local language": None,
    "address in english": "address",
    "address in local language": "address",
    "address": "address",
    "gender": "gender",
    "date of birth": "dob",
    "dob": "dob",
    "mobile": "mobile",
    "mobile number": "mobile",
    "mobile no": "mobile",
    "contact number": "mobile",
    "aadhaar": "aadhaar",
    "aadhar": "aadhaar",
    "aadhaar number": "aadhaar",
    "aadhar number": "aadhaar",
    "aadhaar no": "aadhaar",
    "farmer id": "farmer_id",
    "farmer enrollment number": "farmer_id",
    "enrollment number": "farmer_id",
    "c/o": "father_name",
    "care of": "father_name",
    "father husband name": "father_name",
    "father name": "father_name",
    "husband name": "father_name",
    "state": "state",
    "district": "sub_district",
    "sub district": "sub_district",
    "sub dist": "sub_district",
    "tehsil": "sub_district",
    "village": "village",
    "gram": "village",
    "farmer type": None,
    "type of farmer": None,
    "farmer category": None,
    "bank branch code": None,
    "bank branch": None,
    "branch code": None,
    "ifsc code": None,
    "bank name": None,
}

# Values that are labels/instructions, not real data
JUNK_VALUE_RE = re.compile(
    r"(?:"
    r"local\s*language|in\s*english|in\s*hindi|"
    r"email\s*address|e[\-\s]?mail|"
    r"caste\s*category|category\s*obc|category\s*general|category\s*sc|category\s*st|"
    r"farmer\s*photograph|photograph|photo\s*graph|"
    r"bank\s*&?\s*additional|additional\s*details|"
    r"farmer\s*registry|agristack|agri\s*card|agri\s*stack|"
    r"as\s*per\s*aadhaar|with\s*the\s*state|"
    r"enter\s|optional|select\s|"
    r"^district\s*\||\|\s*sub|village\s*\||"
    r"^male\s*female$|"
    r"^name$|^address$|^gender$|^mobile$"
    r")",
    re.I,
)

NAME_JUNK_RE = re.compile(
    r"(local\s*language|in\s*english|in\s*hindi|as\s*per|aadhaar|photograph|enter|optional|identifier|"
    r"bank\s*branch|branch\s*code|ifsc|account\s*no|"
    r"^(?:type|owner|tenant|lessee|marginal|small|large|big|share\s*cropper)$)",
    re.I,
)

_NAME_CATEGORY_WORDS = frozenset({
    "type", "owner", "tenant", "lessee", "marginal", "small", "large", "big",
    "sharecropper", "cropper", "category", "general", "obc", "sc", "st",
})


def _norm_label(s: str) -> str:
    s = (s or "").lower().strip().rstrip(":")
    if s in ("c/o", "c o"):
        return "c/o"
    return re.sub(r"[^a-z0-9\s/]", "", s).strip()


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    return s.strip(" ,;:-|")


def _trim_at_next_field(value: str) -> str:
    """Stop value when next form label appears in same line (OCR merge)."""
    value = _clean(value)
    m = re.search(
        r"\s+(?:c/o|dob|gender|mobile|aadhar|aadhaar|farmer\s*id|address|state|village|"
        r"farmer\s*type|type\s*of\s*farmer|farmer\s*category)\s*:?",
        value,
        re.I,
    )
    if m:
        value = value[: m.start()].strip()
    m = re.search(r"\s+farmer\s*id\b", value, re.I)
    if m:
        value = value[: m.start()].strip()
    # Drop trailing category tokens stuck after a real name
    value = re.sub(
        r"\s+(?:owner|tenant|lessee|marginal|small|large|big|share\s*cropper)\s*$",
        "",
        value,
        flags=re.I,
    ).strip()
    return value


def _is_junk(value: str) -> bool:
    if not value or len(value) < 2:
        return True
    if JUNK_VALUE_RE.search(value):
        return True
    if value.lower() in ("—", "-", "na", "n/a", "nil", "none"):
        return True
    return False


def _validate_field(field: str, value: str) -> str:
    from utils.text_format import is_placeholder_value

    value = _clean(value)
    if _is_junk(value) or is_placeholder_value(value, field):
        return ""

    if field == "name" or field == "father_name":
        value = _trim_at_next_field(value)
        if "\n" in value or re.search(r"\b(state|survey|village|sub\s*dist|area)\b", value, re.I):
            return ""
        if NAME_JUNK_RE.search(value):
            return ""
        if re.search(r"\b(bank|branch\s*code|ifsc)\b", value, re.I):
            return ""
        if re.search(r"\bfarmer\s*id\b|\bphotograph\b|\benrollment\b", value, re.I):
            return ""
        if re.match(r"^(name|farmer|address|gender|mobile|aadhar|aadhaar|dob|c/o)\s", value, re.I):
            value = re.sub(r"^(name|farmer|address|gender|mobile|aadhar|aadhaar|dob|c/o)\s+", "", value, flags=re.I).strip()
        # Reject Farmer Type / category tokens mistaken for person names
        tokens = [t.lower() for t in re.split(r"\s+", value) if t]
        if field == "name" and (value.lower() in _NAME_CATEGORY_WORDS or (
            len(tokens) == 1 and tokens[0] in _NAME_CATEGORY_WORDS
        )):
            return ""
        if field == "father_name" and value.lower() in (
            "dob", "gender", "male", "female", "mobile", "aadhar", "aadhaar", "name", "address",
            "type", "owner", "tenant",
        ):
            return ""
        if re.search(r"\d{4,}", value):
            return ""
        if len(value) < 2 or len(value) > 80:
            return ""
        if not re.search(r"[A-Za-z\u0900-\u097F]", value):
            return ""
        return value

    if field == "gender":
        g = value.lower().strip()
        if "caste" in g or "category" in g or "obc" in g or "general" in g:
            return ""
        if g in ("male", "m", "पुरुष"):
            return "Male"
        if g in ("female", "f", "महिला", "स्त्री"):
            return "Female"
        if g in ("other", "transgender"):
            return "Other"
        return ""

    if field == "mobile":
        digits = re.sub(r"\D", "", value)
        if re.search(r"email|@", value, re.I):
            return ""
        if re.match(r"^[6-9]\d{9}$", digits):
            return digits
        return ""

    if field == "aadhaar":
        digits = re.sub(r"\D", "", value)
        if len(digits) == 12:
            return digits
        return ""

    if field == "farmer_id":
        if re.search(r"photograph|photo|graph", value, re.I):
            return ""
        if value.lower() in ("number", "no", "id", "enrollment", "registration", "na", "n/a"):
            return ""
        m = re.search(r"(\d{10,12})", value)
        if m:
            return m.group(1)
        if re.match(r"^[A-Z0-9\-/]{6,}$", value, re.I):
            return value
        return ""

    if field == "dob":
        from utils.text_format import normalize_dob
        return normalize_dob(value)

    if field in ("state", "sub_district", "village"):
        if re.search(r"^\||\|$|district\s*\||sub\s*dist", value, re.I):
            return ""
        if re.search(r"survey\s*no|\barea\b|village\s*survey|sub\s*dist\s*village", value, re.I):
            return ""
        if len(value) < 2:
            return ""
        return value

    if field == "address":
        from utils.text_format import is_valid_address
        if re.search(r"local\s*language|in\s*english|bank|additional", value, re.I):
            return ""
        if not is_valid_address(value):
            return ""
        return value

    return value


def _match_label(norm: str) -> str | None:
    if not norm:
        return None
    if norm in EXACT_LABEL_MAP:
        return EXACT_LABEL_MAP[norm]
    # Longest label first so "farmer type" / "name in english" beat bare "name"
    for label, field in sorted(EXACT_LABEL_MAP.items(), key=lambda x: -len(x[0])):
        if norm == label:
            return field
        if norm.startswith(label + " "):
            remainder = norm[len(label):].strip().split()
            # Avoid "Name Type" / "Name Local" mapped as the name field
            if field == "name" and remainder and remainder[0] in (
                "type", "of", "local", "in", "category", "photograph",
            ):
                continue
            return field
        if norm.endswith(" " + label) or norm.endswith("/" + label):
            return field
    return None


def _parse_line(line: str, result: dict[str, str]) -> None:
    line = line.strip()
    if not line:
        return

    # Only colon separator — NOT pipe (tables use pipes)
    if ":" in line:
        label, value = line.split(":", 1)
        label = label.strip()
        raw_value = value.strip()
        field = _match_label(_norm_label(label))
        if field == "father_name" and re.match(r"^,\s*[A-Za-z]", raw_value):
            return
        value = _clean(raw_value)
        if not value:
            return
        if field is None:
            return
        if field:
            validated = _validate_field(field, value)
            if validated and not result.get(field):
                result[field] = validated
        return

    # Inline "Label value" on same line (AgriStack card layout)
    patterns = [
        (r"^name\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)\s*$", "name"),
        (r"^c/o\s*[:\-]\s*(.+)$", "father_name"),
        (r"^dob\s*[:\-]?\s*(\d{1,2}/\d{1,2}/\d{2,4})$", "dob"),
        (r"^gender\s*[:\-]?\s*(male|female)\s*$", "gender"),
        (r"^mobile\s*[:\-]?\s*([6-9]\d{9})$", "mobile"),
        (r"^aadhar?\s*[:\-]?\s*(\d{12})$", "aadhaar"),
        (r"^farmer\s*id\s*[:\-]?\s*(\d{10,12})$", "farmer_id"),
        (r"^address\s*[:\-]?\s*(.+)$", "address"),
    ]
    for pat, field in patterns:
        m = re.match(pat, line, re.I)
        if m:
            validated = _validate_field(field, m.group(1))
            if validated and not result.get(field):
                result[field] = validated


CARD_LABELS: dict[str, list[str]] = {
    "name": ["farmers name in english", "farmer name in english", "name in english", "farmers name", "farmer name", "name"],
    "father_name": ["father husband name", "father name", "husband name", "care of", "c/o", "co"],
    "dob": ["dob", "date of birth"],
    "gender": ["gender"],
    "mobile": ["mobile", "mobile number", "mobile no"],
    "aadhaar": ["aadhar", "aadhaar", "aadhaar number", "aadhar number"],
    "farmer_id": ["farmer enrollment number", "enrollment number", "farmer id"],
    "address": ["address in english", "address"],
}

# Another label — do not treat as data
NEXT_LINE_SKIP = re.compile(
    r"^(name|c/o|co|care\s*of|father|husband|dob|gender|mobile|aadhar|aadhaar|"
    r"farmer\s*id|farmer\s*enrollment|enrollment|farmer\s*type|type(?:\s+of\s+farmer)?|"
    r"owner|tenant|lessee|marginal|photograph|photo|"
    r"address|state|district|survey|area|mera|kisan|agri|caste|category)",
    re.I,
)


def _extract_next_line_values(text: str, result: dict[str, str]) -> None:
    """Card PDFs often put label on one line and value on the next."""
    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n") if ln.strip()]
    for i, line in enumerate(lines):
        norm = _norm_label(line.rstrip(":"))
        for field, labels in CARD_LABELS.items():
            if result.get(field):
                continue
            # Exact label match preferred; allow "name in english" etc.
            matched = False
            for lb in labels:
                if norm == lb or norm.startswith(lb + " "):
                    # Skip "Name Type" style
                    if field == "name" and ("type" in norm or "local" in norm):
                        continue
                    matched = True
                    break
            if not matched:
                continue
            value = ""
            if ":" in line:
                value = _clean(line.split(":", 1)[1])
                validated = _validate_field(field, value)
                if validated:
                    result[field] = validated
                    continue
            if field == "address":
                chunks: list[str] = []
                for j in range(i + 1, min(i + 8, len(lines))):
                    nxt = _clean(lines[j].strip().lstrip(",").strip())
                    if not nxt or NEXT_LINE_SKIP.match(nxt):
                        if chunks:
                            break
                        continue
                    if ADDRESS_FIELD_LINE_RE_LOCAL.match(nxt):
                        break
                    chunks.append(nxt)
                    joined = ", ".join(chunks) if len(chunks) > 1 else chunks[0]
                    validated = _validate_field(field, joined)
                    if validated:
                        result[field] = validated
                        break
                continue
            for j in range(i + 1, min(i + 5, len(lines))):
                nxt = lines[j].strip().lstrip(",").strip()
                if not nxt or NEXT_LINE_SKIP.match(nxt):
                    continue
                if nxt in ("—", "-", ","):
                    continue
                value = _clean(nxt)
                validated = _validate_field(field, value)
                if validated:
                    result[field] = validated
                    break
                # Farmer ID often sits alone as digits a few lines down
                if field == "farmer_id":
                    m = re.search(r"(\d{10,12})", nxt)
                    if m:
                        result[field] = m.group(1)
                        break


ADDRESS_FIELD_LINE_RE_LOCAL = re.compile(
    r"^(?:farmer\s*type|gender|mobile|aadhar|aadhaar|state|district|village|"
    r"sub\s*dist|farmer\s*id|enrollment|date\s*of\s*birth|dob|name|c/o|caste)\s*:?\s*",
    re.I,
)


def _extract_name_and_co(text: str, result: dict[str, str]) -> None:
    """Extract Name and C/O from registry form or printed card text."""
    if not text:
        return

    if not result.get("name"):
        for pat in [
            r"(?:farmer'?s?\s*name\s*(?:in\s*english)?|name\s*in\s*english|(?<!\w)name(?!\w))\s*[:\-]\s*"
            r"([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,59})",
            r"(?:^|\n)\s*name\s*[:\-]\s*([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,59})",
        ]:
            m = re.search(pat, text, re.I)
            if m:
                val = _validate_field("name", m.group(1).strip())
                if val:
                    result["name"] = val.title() if val.islower() and val.isascii() else val
                    break

        if not result.get("name"):
            lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
            for i, line in enumerate(lines[:80]):
                if re.match(
                    r"^(?:farmer'?s?\s*name(?:\s*in\s*english)?|name(?:\s*in\s*english)?)\s*:?\s*$",
                    line,
                    re.I,
                ) and i + 1 < len(lines):
                    for j in range(i + 1, min(i + 5, len(lines))):
                        candidate = lines[j].lstrip(",").strip()
                        if NEXT_LINE_SKIP.match(candidate):
                            continue
                        val = _validate_field("name", candidate)
                        if val and " " in val:  # prefer multi-word person names
                            result["name"] = val.title() if val.islower() and val.isascii() else val
                            break
                        if val and not result.get("name"):
                            result["name"] = val.title() if val.islower() and val.isascii() else val
                    if result.get("name") and " " in result["name"]:
                        break
                m = re.match(
                    r"^(?:farmer'?s?\s*name(?:\s*in\s*english)?|name(?:\s*in\s*english)?)\s*[:\-]\s*(.+)$",
                    line,
                    re.I,
                )
                if m:
                    val = _validate_field("name", m.group(1).strip())
                    if val:
                        result["name"] = val.title() if val.islower() and val.isascii() else val
                        break

    if not result.get("father_name"):
        for pat in [
            r"(?:father\s*/?\s*husband\s*name|care\s*of)\s*[:\-]\s*([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{1,59})",
            r"(?:father(?:'s)?\s*name|husband(?:'s)?\s*name)\s*[:\-]\s*([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{1,59})",
            r"c/o\s*[:\-]\s*(?!,\s*)([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{1,59})",
        ]:
            m = re.search(pat, text, re.I)
            if m:
                val = _validate_field("father_name", m.group(1).strip().lstrip(",").strip())
                if val:
                    result["father_name"] = val.title() if val.islower() and val.isascii() else val
                    break
        if not result.get("father_name"):
            lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
            for i, line in enumerate(lines):
                if not re.match(
                    r"^(?:father\s*/?\s*husband\s*name|father(?:'s)?\s*name|husband(?:'s)?\s*name|care\s*of|c/o)\s*:?\s*$",
                    line,
                    re.I,
                ):
                    continue
                for j in range(i + 1, min(i + 4, len(lines))):
                    nxt = _clean(lines[j])
                    if not nxt or NEXT_LINE_SKIP.match(nxt):
                        continue
                    val = _validate_field("father_name", nxt)
                    if val:
                        result["father_name"] = val
                        break
                if result.get("father_name"):
                    break


def _extract_proper_names(text: str, result: dict[str, str]) -> None:
    """Find English proper names; prefer one near 'Name' label, skip C/O context."""
    if result.get("name"):
        return
    location_words = {
        "nagar", "state", "dist", "sub", "village", "survey", "area", "no",
        "identifier", "jalalpur", "janapur", "uttar", "pradesh", "male", "female",
        "farmer", "photograph", "enrollment", "mobile", "aadhar", "aadhaar",
        "bank", "branch", "code", "ifsc", "account",
    }
    candidates: list[tuple[int, str]] = []
    for m in re.finditer(r"\b([A-Za-z][a-z]+(?:[ \t]+[A-Za-z][a-z]+)+)\b", text, re.I):
        name = m.group(1).strip()
        if "\n" in name or "\r" in name:
            continue
        name = re.sub(r"\s+", " ", name).title()
        if not _validate_field("name", name):
            continue
        words = [w.lower() for w in name.split()]
        if any(w in location_words for w in words):
            continue
        start = m.start()
        ctx = text[max(0, start - 40): start + len(name) + 10].lower()
        if "c/o" in ctx or "care of" in ctx or "father" in ctx or "husband" in ctx:
            continue
        if name.lower().startswith(("name ", "farmer ")):
            continue
        candidates.append((start, name))

    if not candidates:
        return

    # Prefer name closest after "Name" keyword
    name_idx = text.lower().find("name")
    if name_idx >= 0:
        candidates.sort(key=lambda x: abs(x[0] - name_idx))
    result["name"] = candidates[0][1]


def _extract_co_explicit(text: str, result: dict[str, str]) -> None:
    """C/O only from registry labels — not from printed card preview in PDF."""
    if result.get("father_name"):
        return

    registry_patterns = [
        r"(?:father\s*/?\s*husband\s*name|care\s*of)\s*[:\-]\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*)",
        r"(?:father(?:'s)?\s*name|husband(?:'s)?\s*name)\s*[:\-]\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*)",
    ]
    for pat in registry_patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = _validate_field("father_name", m.group(1))
            if val:
                result["father_name"] = val
                return

    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
    for i, line in enumerate(lines):
        if not re.match(r"^c/o\s*:?\s*$", line, re.I):
            continue
        if i + 1 >= len(lines):
            break
        nxt = _clean(lines[i + 1])
        if not nxt or nxt in (",", "—", "-") or NEXT_LINE_SKIP.match(nxt):
            continue
        # Allow single-word father names (common in UP registry)
        if re.match(r"^[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*$", nxt) or re.match(
            r"^[\u0900-\u097F]{2,}(?:\s+[\u0900-\u097F]+)*$", nxt
        ):
            val = _validate_field("father_name", nxt)
            if val:
                result["father_name"] = val
                break


def _extract_registry_address(text: str) -> str:
    """Address from AgriStack registry form — skip Farmer Type and other fields."""
    from utils.text_format import is_valid_address, ADDRESS_FIELD_LINE_RE

    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n") if ln.strip()]
    for i, line in enumerate(lines):
        norm = _norm_label(line.rstrip(":"))
        if norm not in ("address", "address in english") and not norm.startswith("address "):
            if not re.match(r"^address\s*(?:in\s*english)?\s*:", line, re.I):
                continue
        if re.match(r"^address\s*(?:in\s*english)?\s*:", line, re.I):
            part = _clean(line.split(":", 1)[1])
            if is_valid_address(part):
                return part
        for j in range(i + 1, min(i + 8, len(lines))):
            nxt = lines[j].strip()
            if ADDRESS_FIELD_LINE_RE.match(nxt) or NEXT_LINE_SKIP.match(nxt):
                continue
            candidate = _clean(nxt)
            if is_valid_address(candidate):
                return candidate

    block = text.replace("\r\n", "\n")
    for pat in [
        r"address\s*(?:in\s*english)?\s*[:\-]\s*(\d+\s*,.+?)(?=\n\s*(?:Farmer|State|Gender|Mobile|Aadhar|Sub\s*Dist|\Z))",
        r"address\s*(?:in\s*english)?\s*[:\-]\s*([^\n]{15,200})",
    ]:
        m = re.search(pat, block, re.I | re.S)
        if m:
            candidate = re.sub(r"\s+", " ", m.group(1).strip())
            if is_valid_address(candidate):
                return candidate
    return ""


def _extract_address_from_card(text: str) -> str:
    """Full address line(s) from printed Kisan Card back."""
    block = text.replace("\r\n", "\n")
    m = re.search(
        r"address\s*[:\-]\s*(.+?)(?=\n\s*(?:State|Sub\s*Dist|Sub\s*District|Survey|\||UTTAR|Uttar))",
        block,
        re.I | re.S,
    )
    if m:
        addr = re.sub(r"\s+", " ", m.group(1).strip())
        from utils.text_format import is_valid_address
        if is_valid_address(addr):
            return addr

    lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
    for i, line in enumerate(lines):
        if not re.match(r"^address\s*:?\s*$", line, re.I) and not re.match(r"^address\s*:", line, re.I):
            continue
        if re.match(r"^address\s*:", line, re.I):
            part = line.split(":", 1)[1].strip()
            from utils.text_format import is_valid_address
            if is_valid_address(part):
                return part
        chunks = []
        for j in range(i + 1, min(i + 4, len(lines))):
            nxt = lines[j]
            if re.match(r"^(state|sub\s*dist|survey|village|farmer\s*type)\b", nxt, re.I) or "|" in nxt:
                break
            if re.match(r"^(mera|kisan|agri)", nxt, re.I):
                break
            chunks.append(nxt)
        if chunks:
            from utils.text_format import is_valid_address
            joined = " ".join(chunks)
            if is_valid_address(joined):
                return joined
    return ""


def _extract_from_card_layout(text: str, result: dict[str, str]) -> None:
    """Parse text that mirrors printed Kisan Card layout."""
    _extract_name_and_co(text, result)
    _extract_next_line_values(text, result)
    _extract_proper_names(text, result)
    _extract_co_explicit(text, result)

    block = text.replace("\r\n", "\n")
    card_patterns = [
        (r"(?:^|\n)\s*name\s*[:\-]\s*([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,59})(?=\s*(?:\n|$))", "name"),
        (r"dob\s*[:\-]?\s*(\d{1,2}/\d{1,2}/\d{2,4})", "dob"),
        (r"gender\s*[:\-]?\s*(Male|Female)", "gender"),
        (r"mobile\s*[:\-]?\s*([6-9]\d{9})", "mobile"),
        (r"aadhar?\s*[:\-]?\s*(\d{12})", "aadhaar"),
        (r"farmer\s*id\s*[:\-]?\s*(\d{10,12})", "farmer_id"),
        (r"address\s*[:\-]?\s*(\d+\s*,.+)", "address"),
        (r"address\s*[:\-]\s*([A-Za-z][^\n]{10,120})", "address"),
    ]
    for pat, field in card_patterns:
        if result.get(field):
            continue
        m = re.search(pat, block, re.I)
        if m:
            validated = _validate_field(field, m.group(1))
            if validated:
                result[field] = validated

    if not result.get("address"):
        addr = _extract_registry_address(text)
        if addr:
            result["address"] = addr
    if not result.get("address"):
        addr = _extract_address_from_card(text)
        if addr:
            validated = _validate_field("address", addr)
            if validated:
                result["address"] = validated


def _extract_from_pdfplumber(pdf_bytes: bytes) -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                for line in text.split("\n"):
                    _parse_line(line, result)

                # Word-pair extraction for two-column forms
                words = page.extract_words(x_tolerance=4, y_tolerance=4) or []
                lines_map: dict[int, list] = {}
                for w in words:
                    y = round(w["top"] / 5) * 5
                    lines_map.setdefault(y, []).append(w)

                for y in sorted(lines_map.keys()):
                    row = sorted(lines_map[y], key=lambda w: w["x0"])
                    text_line = " ".join(w["text"] for w in row)
                    _parse_line(text_line, result)

                    if ":" not in text_line and len(row) >= 2:
                        mid = len(row) // 2
                        left = " ".join(w["text"] for w in row[:mid])
                        right = " ".join(w["text"] for w in row[mid:])
                        if left and right:
                            _parse_line(f"{left}: {right}", result)
    except Exception:
        pass
    return result


def parse_agristack(pdf_bytes: bytes, text: str = "", *, fast: bool = False) -> dict[str, str]:
    result: dict[str, str] = {
        "name": "", "dob": "", "gender": "", "aadhaar": "", "mobile": "",
        "father_name": "", "address": "", "state": "", "sub_district": "",
        "village": "", "survey_no": "", "area": "", "farmer_id": "",
    }

    # pdfplumber is very slow on Render free — skip in fast/cloud mode
    if not fast and pdf_bytes:
        from_pdf = _extract_from_pdfplumber(pdf_bytes)
        for k, v in from_pdf.items():
            if v:
                result[k] = v

    if text:
        for line in text.split("\n"):
            _parse_line(line, result)
        _extract_from_card_layout(text, result)
        _extract_name_and_co(text, result)

    # Prefer English name patterns in full text
    if not result["name"] and text:
        m = re.search(
            r"(?:farmer'?s?\s*name\s*in\s*english|name\s*in\s*english)\s*[:\-]?\s*"
            r"([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)+)",
            text, re.I,
        )
        if m:
            result["name"] = _validate_field("name", m.group(1))

    # Scan for standalone values if still missing
    if text:
        if not result["mobile"]:
            m = re.search(r"\b([6-9]\d{9})\b", text)
            if m:
                result["mobile"] = m.group(1)
        if not result["aadhaar"]:
            for m in re.finditer(r"\b(\d{12})\b", text):
                num = m.group(1)
                if num != result.get("mobile") and num != result.get("farmer_id"):
                    result["aadhaar"] = num
                    break
        if not result["farmer_id"]:
            for pat in [
                r"farmer\s*(?:enrollment\s*)?(?:number|id|no\.?)\s*[:\-]?\s*(\d{10,12})",
                r"(?:enrollment|registration)\s*(?:number|no\.?|id)?\s*[:\-]?\s*(\d{10,12})",
                r"farmer\s*(?:enrollment\s*)?(?:number|id|no\.?)\s*[:\-]?\s*\n\s*(\d{10,12})",
            ]:
                m = re.search(pat, text, re.I)
                if m:
                    result["farmer_id"] = m.group(1)
                    break
        if not result.get("address"):
            addr = _extract_registry_address(text)
            if addr:
                result["address"] = addr

    return {k: v for k, v in result.items() if v}


def merge_agristack(base: dict[str, Any], agri: dict[str, str]) -> dict[str, Any]:
    """AgriStack parser results take priority over generic parser."""
    from utils.text_format import is_placeholder_value, is_valid_address

    out = dict(base)
    for key, value in agri.items():
        if not value:
            continue
        existing = str(out.get(key, "")).strip()
        if key == "address":
            if is_valid_address(value) and (
                not is_valid_address(existing) or len(value) > len(existing)
            ):
                out[key] = value
            continue
        if key == "name":
            clean_new = _validate_field("name", value)
            if not clean_new:
                continue
            clean_old = _validate_field("name", existing) if existing else ""
            if not clean_old or is_placeholder_value(existing, "name"):
                out[key] = clean_new
                continue
            # Never replace a multi-word person name with a shorter/junk token like "Type"
            new_words = len(clean_new.split())
            old_words = len(clean_old.split())
            if new_words > old_words or (new_words == old_words and len(clean_new) >= len(clean_old)):
                out[key] = clean_new
            continue
        if key in ("father_name", "gender", "mobile", "aadhaar", "farmer_id", "dob"):
            if value and (not existing or is_placeholder_value(existing, key)):
                if not is_placeholder_value(value, key):
                    out[key] = value
            elif value and not is_placeholder_value(value, key):
                out[key] = value
            continue
        if not existing or _is_junk(existing) or "|" in existing:
            out[key] = value
        elif _is_junk(existing):
            out[key] = value
    return out
