from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RideLocationFields(BaseModel):
    pickup_address: str = Field(min_length=3, max_length=255)
    pickup_latitude: float = Field(ge=-90, le=90)
    pickup_longitude: float = Field(ge=-180, le=180)

    dropoff_address: str = Field(min_length=3, max_length=255)
    dropoff_latitude: float = Field(ge=-90, le=90)
    dropoff_longitude: float = Field(ge=-180, le=180)

    estimated_distance_km: float = Field(gt=0, le=500)
    estimated_duration_minutes: float = Field(gt=0, le=1440)

    @field_validator("pickup_address", "dropoff_address")
    @classmethod
    def clean_addresses(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Address must contain at least 3 characters.")
        return value


class FareEstimateRequest(BaseModel):
    category_id: int = Field(gt=0)
    estimated_distance_km: float = Field(gt=0, le=500)
    estimated_duration_minutes: float = Field(gt=0, le=1440)


class FareEstimateResponse(BaseModel):
    category_id: int
    category_name: str
    estimated_distance_km: float
    estimated_duration_minutes: float
    base_fare: float
    distance_charge: float
    time_charge: float
    estimated_fare: float
    currency: str = "INR"


class RideCreateRequest(RideLocationFields):
    category_id: int = Field(gt=0)
    payment_method: Literal["cash", "card", "wallet"] = "cash"


class RideResponse(BaseModel):
    id: int
    customer_id: int
    driver_id: int | None
    vehicle_id: int | None
    category_id: int
    pickup_address: str
    pickup_latitude: float
    pickup_longitude: float
    dropoff_address: str
    dropoff_latitude: float
    dropoff_longitude: float
    estimated_distance_km: float
    estimated_duration_minutes: float
    estimated_fare: float
    final_fare: float | None
    payment_method: str
    payment_status: str
    status: str
    cancellation_reason: str | None
    created_at: datetime
    accepted_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RideTrackingPickup(BaseModel):
    address: str
    latitude: float
    longitude: float


class RideTrackingDriver(BaseModel):
    driver_id: int
    name: str
    average_rating: float | None = None


class RideTrackingVehicle(BaseModel):
    vehicle_id: int
    registration_number: str
    make: str
    model: str
    color: str
    category: str | None = None


class RideTrackingLocation(BaseModel):
    latitude: float
    longitude: float
    updated_at: datetime


class RideTrackingResponse(BaseModel):
    ride_id: int
    status: str
    pickup: RideTrackingPickup
    dropoff: RideTrackingPickup
    driver: RideTrackingDriver | None = None
    vehicle: RideTrackingVehicle | None = None
    driver_location: RideTrackingLocation | None = None
    updated_at: datetime


class RideCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class RidePaymentResponse(BaseModel):
    ride_id: int
    ride_status: str
    payment_method: str
    payment_status: str
    estimated_fare: float
    final_fare: float | None
    currency: str = "INR"



class RideMessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        return value


class RideMessageResponse(BaseModel):
    id: int
    ride_id: int
    sender_id: int
    message: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RideMessageListResponse(BaseModel):
    items: list[RideMessageResponse]
    total: int
    limit: int
    offset: int
