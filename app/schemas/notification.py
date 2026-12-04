from pydantic import BaseModel, Field


class DeviceTokenRegisterRequest(BaseModel):
    token: str = Field(min_length=1, max_length=4096)
    platform: str | None = Field(default=None, max_length=20)


class DeviceTokenResponse(BaseModel):
    message: str
    device_token_id: int
    platform: str | None