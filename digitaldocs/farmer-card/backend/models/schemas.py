from __future__ import annotations

from pydantic import BaseModel, Field
from typing import List, Optional


class LandParcel(BaseModel):
    state: str = ""
    sub_district: str = ""
    village: str = ""
    survey_no: str = ""
    area: str = ""


class FarmerData(BaseModel):
    name: str = ""
    dob: str = ""
    gender: str = ""
    aadhaar: str = ""
    mobile: str = ""
    father_name: str = ""
    address: str = ""
    state: str = ""
    sub_district: str = ""
    village: str = ""
    survey_no: str = ""
    area: str = ""
    farmer_id: str = ""
    land_parcels: List[LandParcel] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    data: FarmerData
    photo_base64: Optional[str] = None
    extraction_method: str = "embedded_text"
    missing_fields: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class CardGenerateRequest(BaseModel):
    data: FarmerData
    photo_base64: Optional[str] = None


class ValidationResult(BaseModel):
    valid: bool
    errors: List[str] = Field(default_factory=list)


class DownloadCreateRequest(BaseModel):
    user_id: str
    format: str = "pdf"
    scheme: str = "mera-kisan"
    data: FarmerData
    photo_base64: Optional[str] = None


class AuthLoginRequest(BaseModel):
    userId: str
    password: str


class UserCreateRequest(BaseModel):
    userId: str
    password: str
    name: str = ""


class UserUpdateRequest(BaseModel):
    password: str = ""
    name: str = ""
