
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, ConfigDict


class DeviceTokenRegisterRequest(BaseModel):
    token: str = Field(min_length=1, max_length=4096)
    platform: str | None = Field(default=None, max_length=20)


class DeviceTokenResponse(BaseModel):
    message: str
    device_token_id: int
    platform: str | None


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    data: dict[str, Any]
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    notifications: list[NotificationResponse]
    total: int
    unread_count: int
    limit: int
    offset: int


class NotificationReadResponse(BaseModel):
    message: str
    notification_id: int
    is_read: bool


class NotificationReadAllResponse(BaseModel):
    message: str
    updated_count: int
