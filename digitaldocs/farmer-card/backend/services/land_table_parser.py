from __future__ import annotations

import io
import re
import pdfplumber
from models.schemas import LandParcel


def _norm_header(cell: str) -> str:
    return re.sub(r"\s+", " ", (cell or "").strip().lower())


def _col_index(headers: list[str], *keywords: str, exclude: tuple[str, ...] = ()) -> int | None:
    for i, h in enumerate(headers):
        if exclude and any(ex in h for ex in exclude):
            continue
        for kw in keywords:
            if kw in h:
                return i
    return None


def _cell(row: list, idx: int | None) -> str:
    if idx is None or idx >= len(row):
        return ""
    return _clean(str(row[idx] or ""))


def _is_aadhaar_like(value: str) -> bool:
    """Reject Aadhaar / S/S no. values mistaken for survey numbers."""
    s = (value or "").strip()
    if not s:
        return False
    digits = re.sub(r"\D", "", s)
    if len(digits) == 12:
        return True
    if re.match(r"^(\d{4}\s+){3}\d{4}$", s):
        return True
    if re.match(r"^\d{4}\s+\d{4}\s+\d{4}", s):
        return True
    return False


def _is_valid_survey(survey: str) -> bool:
    s = (survey or "").strip()
    if not s or len(s) < 1:
        return False
    if _is_aadhaar_like(s):
        return False
    if re.match(r"^\d{1,2}/\d{1,2}/\d{2,4}$", s):
        return False
    if re.search(r"district|sub\s*dist|village|state|survey|area", s, re.I):
        return False
    return bool(re.search(r"\d", s))


def _is_valid_state(state: str) -> bool:
    s = (state or "").strip()
    if not s or len(s) < 4:
        return False
    up = re.sub(r"\s+", " ", s).upper()
    if up in ("NAGAR", "AMBEDKAR", "DIST", "STATE", "UTTAR"):
        return False
    if up.endswith(" NAGAR") and "UTTAR" not in up and "PRADESH" not in up:
        return False
    if re.search(r"district|sub\s*dist|village|survey|area|owner|identifier", up, re.I):
        return False
    return True


def _state_quality(state: str) -> int:
    """Higher = better state value when deduplicating rows."""
    from utils.text_format import format_state

    s = format_state(state)
    if s == "UTTAR PRADESH":
        return 3
    if s and _is_valid_state(s):
        return 2
    return 0


def _parcel_key(p: LandParcel) -> tuple[str, str, str]:
    from utils.text_format import format_survey_no_display

    survey = format_survey_no_display(p.survey_no or "")
    area = re.sub(r"\s+", "", (p.area or "").rstrip(","))
    village = (p.village or "").strip().lower()
    return (survey, area, village)


def _dedupe_land_parcels(parcels: list[LandParcel]) -> list[LandParcel]:
    """Keep one row per survey+area+village; prefer UTTAR PRADESH over district fragments."""
    from utils.text_format import format_state

    best: dict[tuple[str, str, str], LandParcel] = {}
    order: list[tuple[str, str, str]] = []

    for p in parcels:
        if not p.survey_no and not p.area:
            continue
        if p.survey_no and not _is_valid_survey(p.survey_no):
            continue
        if p.state and not _is_valid_state(p.state):
            fixed = format_state(p.state)
            if fixed and _is_valid_state(fixed):
                p = LandParcel(
                    state=fixed,
                    sub_district=p.sub_district,
                    village=p.village,
                    survey_no=p.survey_no,
                    area=p.area,
                )
            else:
                p = LandParcel(
                    state="",
                    sub_district=p.sub_district,
                    village=p.village,
                    survey_no=p.survey_no,
                    area=p.area,
                )

        key = _parcel_key(p)
        if not key[0] and not key[1]:
            continue

        if key not in best:
            order.append(key)
            best[key] = p
            continue

        existing = best[key]
        if _state_quality(p.state) > _state_quality(existing.state):
            p = LandParcel(
                state=p.state or existing.state,
                sub_district=p.sub_district or existing.sub_district,
                village=p.village or existing.village,
                survey_no=p.survey_no or existing.survey_no,
                area=p.area or existing.area,
            )
            best[key] = p
        elif not existing.state and p.state:
            best[key] = LandParcel(
                state=p.state,
                sub_district=existing.sub_district or p.sub_district,
                village=existing.village or p.village,
                survey_no=existing.survey_no or p.survey_no,
                area=existing.area or p.area,
            )

    result = [best[k] for k in order]
    default_state = next((format_state(p.state) for p in result if format_state(p.state)), "")
    if default_state:
        result = [
            LandParcel(
                state=format_state(p.state) or default_state,
                sub_district=p.sub_district,
                village=p.village,
                survey_no=p.survey_no,
                area=p.area,
            )
            for p in result
        ]
    return result


def _is_valid_area(area: str) -> bool:
    from utils.text_format import is_valid_area
    return is_valid_area(area)


def _is_area_placeholder(raw: str) -> bool:
    s = (raw or "").strip()
    if not s:
        return True
    if s in ("—", "-", "–", "_", "NA", "N/A"):
        return True
    if all(ch in "-–—_�" for ch in s):
        return True
    return False


_AGRISTACK_LAND_ROW = re.compile(
    r"^(?P<state>UTTAR\s+PRADESH|UTTARAKHAND|BIHAR|MADHYA\s+PRADESH|RAJASTHAN|"
    r"HARYANA|PUNJAB|JHARKHAND|CHHATTISGARH|ODISHA|WEST\s+BENGAL)\s+"
    r"(?:(?P<district>[A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,40}?)\s+)?"
    r"(?P<sub>[A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,40}?)\s+"
    r"(?P<village>[A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'-]{0,40}?)\s+"
    r"(?P<survey>\d{1,4}(?:\s*/\s*\d{1,4})?)\s+"
    r"(?P<area>0\.\d{1,6})\s*,?\s*$",
    re.I,
)

# Fallback: state … survey … 0.xxx anywhere on a line (multi-word middle ok)
_LAND_ROW_FLEX = re.compile(
    r"(?P<state>UTTAR\s+PRADESH|UTTARAKHAND|BIHAR|MADHYA\s+PRADESH|RAJASTHAN|"
    r"HARYANA|PUNJAB|JHARKHAND|CHHATTISGARH)\s+"
    r"(?P<middle>.+?)\s+"
    r"(?P<survey>\d{1,4}(?:\s*/\s*\d{1,4})?)\s+"
    r"(?P<area>0\.\d{1,6})\s*,?\s*$",
    re.I,
)


def _parse_space_table_rows(text: str) -> list[LandParcel]:
    """Parse AgriStack land rows: STATE [District] SubDist Village Survey 0.xxx"""
    parcels: list[LandParcel] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.strip()
        if not line or "|" in line:
            continue
        low = line.lower()
        if "survey" in low and "area" in low and not re.search(r"0\.\d", line):
            continue
        if low.startswith("address") or low.startswith("farmer"):
            continue
        from utils.text_format import format_state, format_survey_no_display

        m = _AGRISTACK_LAND_ROW.match(line)
        state = sub = village = survey = area = ""
        if m:
            state = format_state(_clean(m.group("state")))
            sub = _clean(m.group("sub") or "")
            village = _clean(m.group("village") or "")
            # If optional district captured, prefer it as sub_district when sub looks like village-only
            district = _clean(m.group("district") or "")
            if district and not sub:
                sub = district
            elif district and sub:
                # Registry often: State | District | Sub District | Village
                # When 4 location tokens exist, district is District and sub is Sub Dist
                pass
            survey = format_survey_no_display(_clean(m.group("survey")))
            area = _normalize_area(m.group("area"))
        else:
            m2 = _LAND_ROW_FLEX.search(line)
            if not m2:
                continue
            state = format_state(_clean(m2.group("state")))
            middle = _clean(m2.group("middle"))
            survey = format_survey_no_display(_clean(m2.group("survey")))
            area = _normalize_area(m2.group("area"))
            # Split middle into sub + village (last token(s) = village)
            parts = [p for p in middle.split() if p]
            # Drop header words
            parts = [p for p in parts if p.lower() not in (
                "district", "sub", "dist", "village", "state", "no", "s", "ss",
            )]
            if len(parts) >= 2:
                village = parts[-1]
                sub = " ".join(parts[:-1])
            elif parts:
                sub = parts[0]

        if re.search(r"district|sub\s*dist|village|state|survey|area", state, re.I):
            continue
        if not _is_valid_survey(survey) and not _is_valid_area(area):
            continue
        if re.search(r"^(district|sub|village|state)$", sub, re.I):
            sub = ""
        if re.search(r"^(district|sub|village|state)$", village, re.I):
            village = ""
        parcels.append(
            LandParcel(
                state=state,
                sub_district=sub,
                village=village,
                survey_no=survey if _is_valid_survey(survey) else "",
                area=area if _is_valid_area(area) else "",
            )
        )
    return parcels


def _parse_land_rows_from_text(text: str) -> list[LandParcel]:
    """Combine pipe + space land table parsers from extracted PDF text."""
    parcels = _parse_pipe_table_rows(text)
    space_parcels = _parse_space_table_rows(text)
    if not parcels:
        return space_parcels
    if not space_parcels:
        return parcels
    # Prefer space rows when they carry area (registry PDF layout)
    if any(p.area for p in space_parcels):
        merged: list[LandParcel] = []
        for p in space_parcels + parcels:
            merged.append(p)
        return _dedupe_land_parcels(merged)
    return parcels


def _extract_land_from_words(pdf_bytes: bytes) -> list[LandParcel]:
    """Extract land table using pdfplumber word column positions."""
    parcels: list[LandParcel] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                words = page.extract_words(x_tolerance=3, y_tolerance=3) or []
                if not words:
                    continue

                lines: dict[int, list[dict]] = {}
                for w in words:
                    y = round(w["top"])
                    lines.setdefault(y, []).append(w)

                header_y: int | None = None
                col_bounds: list[tuple[str, float, float]] = []

                for y in sorted(lines.keys()):
                    row = sorted(lines[y], key=lambda w: w["x0"])
                    texts = [w["text"] for w in row]
                    joined = " ".join(texts).lower()
                    if "survey" not in joined or "area" not in joined:
                        continue

                    header_y = y
                    labeled: list[tuple[str, float]] = []
                    i = 0
                    while i < len(row):
                        w = row[i]
                        label = w["text"].lower()
                        if label == "state":
                            labeled.append(("state", w["x0"]))
                        elif label == "sub" and i + 1 < len(row) and row[i + 1]["text"].lower() == "dist":
                            labeled.append(("sub_district", w["x0"]))
                            i += 1
                        elif label in ("sub", "dist", "sub dist"):
                            labeled.append(("sub_district", w["x0"]))
                        elif label == "village":
                            labeled.append(("village", w["x0"]))
                        elif label == "survey" and i + 1 < len(row) and row[i + 1]["text"].lower() == "no":
                            labeled.append(("survey_no", w["x0"]))
                            i += 1
                        elif label in ("survey", "no"):
                            labeled.append(("survey_no", w["x0"]))
                        elif label == "area":
                            labeled.append(("area", w["x0"]))
                        i += 1

                    if not labeled:
                        xs = [w["x0"] for w in row]
                        names = ["state", "sub_district", "village", "survey_no", "area"]
                        for idx, x in enumerate(xs[:5]):
                            labeled.append((names[idx], x))

                    labeled.sort(key=lambda b: b[1])
                    col_bounds = []
                    for idx, (name, x0) in enumerate(labeled):
                        x1 = labeled[idx + 1][1] if idx + 1 < len(labeled) else page.width
                        col_bounds.append((name, x0 - 2, x1 - 2))
                    break

                if header_y is None or not col_bounds:
                    continue

                for y in sorted(lines.keys()):
                    if y <= header_y:
                        continue
                    row = sorted(lines[y], key=lambda w: w["x0"])
                    if not row:
                        continue
                    cells: dict[str, str] = {name: "" for name, _, _ in col_bounds}
                    for w in row:
                        for name, x0, x1 in col_bounds:
                            if x0 <= w["x0"] < x1:
                                cells[name] = f"{cells[name]} {w['text']}".strip()
                                break

                    survey = _clean(cells.get("survey_no", ""))
                    raw_area = cells.get("area", "")
                    area = _normalize_area(raw_area) if not _is_area_placeholder(raw_area) else ""
                    if not _is_valid_survey(survey) and not _is_valid_area(area):
                        continue

                    state_val = _clean(cells.get("state", ""))
                    sub_val = _clean(cells.get("sub_district", ""))
                    village_val = _clean(cells.get("village", ""))
                    if re.search(r"district|sub\s*dist|^\|", state_val, re.I):
                        state_val = ""
                    if re.search(r"village|^\|", sub_val, re.I):
                        sub_val = ""
                    from utils.text_format import format_state, format_survey_no_display
                    state_val = format_state(state_val)
                    survey = format_survey_no_display(survey)

                    parcels.append(
                        LandParcel(
                            state=state_val,
                            sub_district=sub_val,
                            village=village_val,
                            survey_no=survey if _is_valid_survey(survey) else "",
                            area=area if _is_valid_area(area) else "",
                        )
                    )
    except Exception:
        pass
    return parcels


def _parse_pipe_table_rows(text: str) -> list[LandParcel]:
    parcels: list[LandParcel] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if "|" not in line:
            continue
        low = line.lower()
        if "survey" in low and "area" in low:
            continue
        raw_parts = line.split("|")
        parts = [_clean(p) for p in raw_parts]
        if len(parts) < 5:
            continue
        survey = parts[3]
        area = _normalize_area(raw_parts[4] if len(raw_parts) > 4 else "")
        if not _is_valid_survey(survey) and not _is_valid_area(area):
            continue
        parcels.append(
            LandParcel(
                state=parts[0],
                sub_district=parts[1],
                village=parts[2],
                survey_no=survey if _is_valid_survey(survey) else "",
                area=area if _is_valid_area(area) else "",
            )
        )
    return parcels


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r",\s*,+", ", ", s)
    return s.strip(" ,;:-|")


def _clean_area(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _normalize_area(raw: str) -> str:
    from utils.text_format import format_area, parse_area_value
    parsed = parse_area_value(raw)
    if parsed:
        return format_area(parsed).rstrip(",")
    return ""


def _fill_areas_by_survey(parcels: list[LandParcel], text: str) -> None:
    """Match hectare decimals on the same text line as each survey number."""
    if not parcels or not text:
        return

    from utils.text_format import parse_area_value

    for p in parcels:
        if p.area or not p.survey_no:
            continue
        survey_key = p.survey_no.split()[0]
        if not survey_key or not survey_key.isdigit():
            continue
        for line in text.replace("\r\n", "\n").split("\n"):
            if survey_key not in line:
                continue
            for d in re.findall(r"\b(\d+\.\d+)\b", line):
                parsed = parse_area_value(d)
                if parsed:
                    p.area = parsed
                    break
            if p.area:
                break


def _fill_areas_from_text(parcels: list[LandParcel], text: str) -> None:
    """Pair hectare decimals from OCR/text with parcels missing area."""
    if not parcels or not text:
        return
    if all(p.area for p in parcels):
        return

    _fill_areas_by_survey(parcels, text)
    if all(p.area for p in parcels):
        return

    from utils.text_format import parse_area_value

    # Collect hectare decimals only from land-table rows (not whole document)
    line_areas: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        low = line.lower()
        if "survey" in low and "area" in low and not re.search(r"0\.\d", line):
            continue
        if not re.search(r"\d", line):
            continue

        if "|" in line:
            parts = line.split("|")
            if len(parts) >= 5:
                area = _normalize_area(parts[4])
                if area:
                    line_areas.append(area)
            continue

        m = _AGRISTACK_LAND_ROW.match(line.strip())
        if m:
            area = _normalize_area(m.group("area"))
            if area:
                line_areas.append(area)

    if not line_areas:
        return

    # De-dupe while preserving order
    seen: set[str] = set()
    unique_areas: list[str] = []
    for a in line_areas:
        if a not in seen:
            seen.add(a)
            unique_areas.append(a)

    ai = 0
    for p in parcels:
        if p.area:
            continue
        if ai < len(unique_areas):
            p.area = unique_areas[ai]
            ai += 1


def _assign_areas_from_field(parcels: list[LandParcel], area_field: str) -> None:
    """Spread comma-separated area values from the form onto land rows."""
    if not parcels or not area_field:
        return

    from utils.text_format import parse_area_value

    areas: list[str] = []
    for part in re.split(r",\s*", area_field):
        parsed = parse_area_value(part.strip().rstrip(","))
        if parsed:
            areas.append(parsed)
    if not areas:
        return

    ai = 0
    for p in parcels:
        if p.area:
            continue
        if ai < len(areas):
            p.area = areas[ai]
            ai += 1


def _default_col_map(num_cols: int) -> dict[str, int]:
    """Fallback column order for land tables."""
    if num_cols >= 10:
        # AgriStack registry: State, District, Sub District, Village, S No., S/S no., ...
        return {
            "state": 0,
            "sub_district": 2,
            "village": 3,
            "survey_no": 4,
            "area": 10 if num_cols >= 11 else 9,
        }
    if num_cols >= 5:
        return {"state": 0, "sub_district": 1, "village": 2, "survey_no": 3, "area": 4}
    if num_cols == 4:
        return {"state": 0, "sub_district": 1, "village": 2, "survey_no": 3, "area": 3}
    return {}


def _parcels_from_pdfplumber_table(table: list) -> list[LandParcel]:
    """Parse one pdfplumber table into land parcels (shared by full + limited paths)."""
    parcels: list[LandParcel] = []
    if not table or len(table) < 2:
        return parcels

    header_row_idx = None
    col_map: dict[str, int] = {}

    for i, row in enumerate(table):
        cells = [_norm_header(str(c or "")) for c in row]
        joined = " ".join(cells)
        is_land_table = (
            ("survey" in joined and "area" in joined)
            or ("s no" in joined and "extent" in joined)
            or (
                "state" in joined
                and "village" in joined
                and ("s no" in joined or "survey" in joined)
            )
        )
        if not is_land_table:
            continue
        header_row_idx = i
        col_map = {
            "state": _col_index(cells, "state", "state/ut"),
            "sub_district": _col_index(
                cells, "sub district", "sub-district", "subdistrict", "tehsil", "district"
            ),
            "village": _col_index(cells, "village", "gram"),
            "survey_no": _col_index(
                cells,
                "s no.",
                "s no",
                "survey no",
                "survey no.",
                "khasra",
                "gata",
                exclude=("s/s", "owner", "identifier", "extent", "share"),
            ),
            "area": _col_index(
                cells,
                "extent total area",
                "extent assigned area",
                "area (ha)",
                "hectare",
                "rakba",
                " ha",
                exclude=("owner", "identifier", "share", "type"),
            ),
        }
        defaults = _default_col_map(len(cells))
        for key, idx in defaults.items():
            if col_map.get(key) is None:
                col_map[key] = idx
        break

    if header_row_idx is None:
        return parcels

    for row in table[header_row_idx + 1 :]:
        if not row:
            continue
        survey = _cell(row, col_map.get("survey_no"))
        raw_area = ""
        area_idx = col_map.get("area")
        if area_idx is not None and area_idx < len(row):
            raw_area = str(row[area_idx] or "")
        if not raw_area and len(row) >= 5:
            raw_area = str(row[-1] or "")
        area = _normalize_area(raw_area)
        if not _is_valid_survey(survey) and not _is_valid_area(area):
            continue
        if not _is_valid_survey(survey):
            survey = ""
        if not _is_valid_area(area):
            area = ""
        if not survey and not area:
            continue

        state_val = _cell(row, col_map.get("state"))
        sub_val = _cell(row, col_map.get("sub_district"))
        village_val = _cell(row, col_map.get("village"))
        if re.search(r"district|sub\s*dist|^\|", state_val, re.I):
            state_val = ""
        if re.search(r"village|^\|", sub_val, re.I):
            sub_val = ""
        from utils.text_format import format_state, format_survey_no_display

        state_val = format_state(state_val)
        survey = format_survey_no_display(survey)

        parcels.append(
            LandParcel(
                state=state_val,
                sub_district=sub_val,
                village=village_val,
                survey_no=survey,
                area=area,
            )
        )
    return parcels


def _extract_land_tables_limited(pdf_bytes: bytes, max_pages: int = 2) -> list[LandParcel]:
    """Fast fallback: pdfplumber tables only on pages that look like land tables."""
    parcels: list[LandParcel] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            checked = 0
            for page in pdf.pages:
                preview = (page.extract_text() or "").lower()
                if not (
                    ("survey" in preview and "area" in preview)
                    or ("s no" in preview and "extent" in preview)
                    or ("village" in preview and "state" in preview and "0." in preview)
                ):
                    continue
                checked += 1
                for table in page.extract_tables() or []:
                    parcels.extend(_parcels_from_pdfplumber_table(table))
                if checked >= max_pages:
                    break
    except Exception:
        pass
    return parcels


def extract_land_parcels(pdf_bytes: bytes, text: str = "", *, fast: bool = False) -> list[LandParcel]:
    """Extract land rows. fast=True prefers text; falls back to one pdfplumber pass if empty."""
    if fast:
        text_parcels: list[LandParcel] = []
        if text:
            text_parcels = _parse_land_rows_from_text(text)
            _fill_areas_from_text(text_parcels, text)
            text_parcels = _dedupe_land_parcels(text_parcels)
        # Keep cloud path fast: only open pdfplumber when text found no survey rows
        if text_parcels and any(p.survey_no for p in text_parcels):
            return text_parcels
        table_parcels = _extract_land_tables_limited(pdf_bytes, max_pages=2)
        if table_parcels:
            if text:
                _fill_areas_from_text(table_parcels, text)
            return _dedupe_land_parcels(table_parcels)
        return text_parcels

    parcels: list[LandParcel] = []

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables() or []:
                    parcels.extend(_parcels_from_pdfplumber_table(table))
    except Exception:
        pass

    text_parcels: list[LandParcel] = []
    if text:
        text_parcels = _parse_land_rows_from_text(text)
        _fill_areas_from_text(text_parcels, text)

    # Text rows with hectare decimals beat word-position rows (card PDF has no area)
    if text_parcels and any(p.area for p in text_parcels):
        return _dedupe_land_parcels(text_parcels)

    if not parcels:
        word_parcels = _extract_land_from_words(pdf_bytes)
        if word_parcels:
            parcels = word_parcels

    if not parcels and text_parcels:
        parcels = text_parcels

    if text and parcels:
        _fill_areas_from_text(parcels, text)
        if text_parcels and not any(p.area for p in parcels):
            _apply_areas_by_survey(parcels, text_parcels)

    return _dedupe_land_parcels(parcels if parcels else text_parcels)


def _apply_areas_by_survey(target: list[LandParcel], source: list[LandParcel]) -> None:
    """Copy area from source rows onto target rows with matching survey number."""
    by_survey: dict[str, str] = {}
    for p in source:
        if p.survey_no and p.area:
            key = p.survey_no.split()[0]
            by_survey[p.survey_no] = p.area
            by_survey[key] = p.area
    for p in target:
        if p.area or not p.survey_no:
            continue
        if p.survey_no in by_survey:
            p.area = by_survey[p.survey_no]
        else:
            key = p.survey_no.split()[0]
            if key in by_survey:
                p.area = by_survey[key]


def merge_parcels_into_fields(data: dict, parcels: list[LandParcel]) -> dict:
    if not parcels:
        return data

    # Land table is authoritative for location + survey data
    if parcels[0].state:
        data["state"] = parcels[0].state
    if parcels[0].sub_district:
        data["sub_district"] = parcels[0].sub_district
    if parcels[0].village:
        data["village"] = parcels[0].village

    from utils.text_format import dedupe_values, format_area, is_valid_area

    _assign_areas_from_field(parcels, str(data.get("area", "")))

    surveys = [p.survey_no for p in parcels if p.survey_no]
    areas = []
    for p in parcels:
        if p.area and is_valid_area(p.area):
            areas.append(format_area(p.area))
    areas = dedupe_values(areas)
    if surveys and not data.get("survey_no"):
        data["survey_no"] = ", ".join(dict.fromkeys(surveys))
    if areas and not data.get("area"):
        data["area"] = ", ".join(areas)

    data["land_parcels"] = [p.model_dump() for p in _dedupe_land_parcels(parcels)]
    return data
