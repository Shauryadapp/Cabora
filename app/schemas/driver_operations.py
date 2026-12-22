
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.ride import RideResponse


class DriverLocationRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class DriverLocationResponse(BaseModel):
    driver_id: int
    latitude: float
    longitude: float
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DriverOnlineResponse(BaseModel):
    driver_id: int
    is_online: bool
    message: str


class AvailableRideResponse(BaseModel):
    id: int
    customer_name: str
    customer_average_rating: float | None = None
    category_id: int
    pickup_address: str
    pickup_latitude: float
    pickup_longitude: float
    dropoff_address: str
    estimated_distance_km: float
    estimated_duration_minutes: float
    estimated_fare: float
    payment_method: str
    created_at: datetime
    distance_from_driver_km: float

    model_config = ConfigDict(from_attributes=True)


class DriverRideHistoryResponse(BaseModel):
    items: list[RideResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class DriverEarningsResponse(BaseModel):
    total_earnings: float
    total_paid_rides: int
    today_earnings: float
    today_paid_rides: int
    monthly_earnings: float
    monthly_paid_rides: int
