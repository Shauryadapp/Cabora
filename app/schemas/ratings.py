
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RatingCreate(BaseModel):
    ride_id: int
    rated_user_id: int
    rating: int = Field(ge=1, le=5)
    review: str | None = Field(default=None, max_length=500)


class RatingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ride_id: int
    rater_id: int
    rated_user_id: int
    rating: int
    review: str | None
    created_at: datetime
