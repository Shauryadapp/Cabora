
import asyncio
import logging

from firebase_admin import messaging
from firebase_admin.exceptions import FirebaseError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device_token import DeviceToken
from app.models.notification import Notification
from app.services.firebase import initialize_firebase
from app.services.push_notifications import send_push_notification


logger = logging.getLogger(__name__)


async def create_notification(
    db: AsyncSession,
    user_id: int,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> None:
    payload = data or {}

    notification = Notification(
        user_id=user_id,
        title=title,
        body=body,
        data=payload,
    )

    db.add(notification)
    await db.commit()

    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.user_id == user_id,
            DeviceToken.is_active.is_(True),
        )
    )
    devices = result.scalars().all()

    if not devices:
        return

    try:
        initialize_firebase()
    except Exception:
        logger.exception(
            "Firebase initialization failed for user %s.",
            user_id,
        )
        return

    tokens_deactivated = False

    for device in devices:
        try:
            await asyncio.to_thread(
                send_push_notification,
                token=device.token,
                title=title,
                body=body,
                data=payload,
            )

        except messaging.UnregisteredError:
            device.is_active = False
            tokens_deactivated = True

            logger.warning(
                "Deactivated unregistered device token %s.",
                device.id,
            )

        except FirebaseError:
            logger.exception(
                "Push notification failed for device %s.",
                device.id,
            )

        except Exception:
            logger.exception(
                "Unexpected notification delivery error for device %s.",
                device.id,
            )

    if tokens_deactivated:
        await db.commit()
