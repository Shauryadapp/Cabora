from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DriverApprovalRequest(BaseModel):
    approval_status: Literal["approved", "rejected"]


class DocumentVerificationRequest(BaseModel):
    verification_status: Literal["approved", "rejected"]


class VehicleApprovalRequest(BaseModel):
    is_active: bool


class AdminDriverResponse(BaseModel):
    id: int
    user_id: int
    license_number: str
    approval_status: str
    is_online: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminDocumentResponse(BaseModel):
    id: int
    driver_id: int
    document_type: str
    verification_status: str
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminVehicleResponse(BaseModel):
    id: int
    driver_id: int
    category_id: int
    registration_number: str
    make: str
    model: str
    color: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)