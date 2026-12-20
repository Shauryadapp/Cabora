from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DriverRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    license_number: str = Field(min_length=3, max_length=100)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")

        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        value = value.strip()

        if value.startswith("+"):
            digits = value[1:]
            if not digits.isdigit():
                raise ValueError("Phone number must contain digits and an optional leading +.")
        elif not value.isdigit():
            raise ValueError("Phone number must contain digits and an optional leading +.")

        return value

    @field_validator("license_number")
    @classmethod
    def normalize_license_number(cls, value: str) -> str:
        value = value.strip().upper()

        if not value:
            raise ValueError("License number is required.")

        return value


class DriverResponse(BaseModel):
    id: int
    user_id: int
    license_number: str
    approval_status: str
    is_online: bool
    residential_address: str | None = None
    work_address: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DriverAddressesUpdateRequest(BaseModel):
    residential_address: str | None = Field(default=None, max_length=500)
    work_address: str | None = Field(default=None, max_length=500)

    @field_validator("residential_address", "work_address")
    @classmethod
    def clean_address(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def require_at_least_one_address(self):
        if not self.model_fields_set.intersection(
            {"residential_address", "work_address"}
        ):
            raise ValueError("Provide at least one address to update.")

        return self    


class DriverRegistrationResponse(BaseModel):
    message: str
    user_id: int
    driver: DriverResponse

class DriverDocumentResponse(BaseModel):
    id: int
    driver_id: int
    document_type: str
    verification_status: str
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)