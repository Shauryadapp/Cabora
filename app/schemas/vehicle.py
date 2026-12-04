
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VehicleRegisterRequest(BaseModel):
    category_id: int = Field(gt=0)
    registration_number: str = Field(min_length=3, max_length=30)
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    color: str = Field(min_length=1, max_length=40)

    @field_validator("registration_number")
    @classmethod
    def normalize_registration_number(cls, value: str) -> str:
        value = value.strip().upper()

        if not value:
            raise ValueError("Registration number is required.")

        return value

    @field_validator("make", "model", "color")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value


class VehicleResponse(BaseModel):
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
