
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from firebase_admin import messaging
from firebase_admin.exceptions import FirebaseError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.device_token import DeviceToken
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.notification import (
    DeviceTokenRegisterRequest,
    DeviceTokenResponse,
)
from app.services.firebase import initialize_firebase
from app.services.push_notifications import send_push_notification


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


@router.post(
    "/register-device",
    response_model=DeviceTokenResponse,
    status_code=status.HTTP_200_OK,
)
async def register_device_token(
    data: DeviceTokenRegisterRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    token = data.token.strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Device token cannot be empty.",
        )

    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.token == token
        )
    )

    device_token = result.scalar_one_or_none()

    if device_token is None:
        device_token = DeviceToken(
            user_id=current_user.id,
            token=token,
            platform=data.platform,
            is_active=True,
        )

        db.add(device_token)

    else:
        device_token.user_id = current_user.id
        device_token.platform = data.platform
        device_token.is_active = True
        device_token.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(device_token)

    return DeviceTokenResponse(
        message="Device token registered successfully.",
        device_token_id=device_token.id,
        platform=device_token.platform,
    )


@router.post("/test-push")
async def test_push_notification(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    initialize_firebase()

    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.user_id == current_user.id,
            DeviceToken.is_active.is_(True),
        )
    )

    device_tokens = result.scalars().all()

    if not device_tokens:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "No active device tokens found. "
                "Register a device token first."
            ),
        )

    sent_count = 0
    failed_count = 0
    tokens_deactivated = 0
    results = []

    for device in device_tokens:
        try:
            message_id = send_push_notification(
                token=device.token,
                title="Taxi App Test",
                body="Your push notification setup is working!",
                data={
                    "event": "test_notification",
                    "user_id": str(current_user.id),
                },
            )

            sent_count += 1

            results.append(
                {
                    "device_token_id": device.id,
                    "status": "sent",
                    "message_id": message_id,
                }
            )

        except messaging.UnregisteredError:
            device.is_active = False
            failed_count += 1
            tokens_deactivated += 1

            results.append(
                {
                    "device_token_id": device.id,
                    "status": "failed",
                    "error": "Device token is unregistered.",
                    "token_deactivated": True,
                }
            )

        except FirebaseError as error:
            failed_count += 1

            results.append(
                {
                    "device_token_id": device.id,
                    "status": "failed",
                    "error": str(error),
                    "token_deactivated": False,
                }
            )

    if tokens_deactivated:
        await db.commit()

    return {
        "message": "Push notification test completed.",
        "sent": sent_count,
        "failed": failed_count,
        "tokens_deactivated": tokens_deactivated,
        "results": results,
    }
