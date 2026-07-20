from __future__ import annotations

import re
from models.schemas import FarmerData, ValidationResult
from utils.text_format import normalize_dob


REQUIRED_FIELDS = ["name", "farmer_id"]
AADHAAR_PATTERN = re.compile(r"^\d{4}\s?\d{4}\s?\d{4}$")
MOBILE_PATTERN = re.compile(r"^[6-9]\d{9}$")


def validate_farmer_data(data: FarmerData) -> ValidationResult:
    errors: list[str] = []

    for field in REQUIRED_FIELDS:
        if not getattr(data, field, "").strip():
            errors.append(f"{field.replace('_', ' ').title()} is required")

    if data.aadhaar.strip():
        cleaned = data.aadhaar.replace(" ", "")
        if not re.match(r"^\d{12}$", cleaned):
            errors.append("Aadhaar must be 12 digits")
        else:
            data.aadhaar = cleaned

    if data.mobile.strip():
        cleaned = re.sub(r"\D", "", data.mobile)
        if not MOBILE_PATTERN.match(cleaned):
            errors.append("Mobile must be a valid 10-digit Indian number")
        else:
            data.mobile = cleaned

    if data.dob.strip():
        normalized = normalize_dob(data.dob)
        if not normalized:
            errors.append("DOB should be in DD/MM/YYYY or DD-MM-YYYY format")
        else:
            data.dob = normalized
    return ValidationResult(valid=len(errors) == 0, errors=errors)
