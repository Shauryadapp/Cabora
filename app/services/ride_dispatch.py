
import asyncio
import logging

from firebase_admin import messaging
from firebase_admin.exceptions import FirebaseError
from sqlalchemy import select

from app.database import SessionLocal
from app.models.device_token import DeviceToken
from app.models.driver import Driver
from app.models.notification import Notification
from app.models.ride import Ride
from app.services.driver_matching import find_nearby_drivers
from app.services.firebase import initialize_firebase
from app.services.push_notifications import send_push_notification


logger = logging.getLogger(__name__)


async def dispatch_ride_request(
    ride_id: int,
    excluded_driver_ids: set[int] | None = None,
) -> None:
    async with SessionLocal() as db:
        try:
            ride_result = await db.execute(
                select(Ride).where(Ride.id == ride_id)
            )
            ride = ride_result.scalar_one_or_none()

            if ride is None or ride.status != "searching":
                return

            excluded_ids = set(excluded_driver_ids or set())

            if ride.last_cancelled_driver_id is not None:
                excluded_ids.add(ride.last_cancelled_driver_id)

            nearby_drivers = await find_nearby_drivers(
                db=db,
                pickup_latitude=ride.pickup_latitude,
                pickup_longitude=ride.pickup_longitude,
                category_id=ride.category_id,
                radius_km=20.0,
                excluded_driver_ids=excluded_ids or None,
            )

            if not nearby_drivers:
                logger.info(
                    "No nearby drivers found for ride %s.",
                    ride_id,
                )
                return

            driver_ids = list({
                item["driver_id"] for item in nearby_drivers
            })

            driver_result = await db.execute(
                select(Driver.id, Driver.user_id).where(
                    Driver.id.in_(driver_ids)
                )
            )

            driver_users = {
                driver_id: user_id
                for driver_id, user_id in driver_result.all()
            }

            user_driver_map = {
                user_id: driver_id
                for driver_id, user_id in driver_users.items()
            }

            title = "New Ride Request"
            body = (
                f"A new ride request is available. "
                f"Pickup: {ride.pickup_address}"
            )

            notifications = [
                Notification(
                    user_id=user_id,
                    title=title,
                    body=body,
                    data={
                        "event": "ride.request",
                        "ride_id": str(ride.id),
                        "driver_id": str(driver_id),
                    },
                )
                for driver_id, user_id in driver_users.items()
            ]

            db.add_all(notifications)
            await db.commit()

            logger.info(
                "Persistent ride notifications created for %s drivers.",
                len(notifications),
            )

            user_ids = list(user_driver_map.keys())

            token_result = await db.execute(
                select(DeviceToken).where(
                    DeviceToken.user_id.in_(user_ids),
                    DeviceToken.is_active.is_(True),
                )
            )

            device_tokens = token_result.scalars().all()

            if not device_tokens:
                logger.info(
                    "No active device tokens found for ride %s. "
                    "Persistent notifications were saved.",
                    ride_id,
                )
                return

            initialize_firebase()

            sent_count = 0
            failed_count = 0
            tokens_deactivated = 0

            for device in device_tokens:
                driver_id = user_driver_map.get(device.user_id)

                if driver_id is None:
                    continue

                try:
                    await asyncio.to_thread(
                        send_push_notification,
                        token=device.token,
                        title=title,
                        body=body,
                        data={
                            "event": "ride.request",
                            "ride_id": str(ride.id),
                            "driver_id": str(driver_id),
                        },
                    )

                    sent_count += 1

                except messaging.UnregisteredError:
                    device.is_active = False
                    failed_count += 1
                    tokens_deactivated += 1

                    logger.warning(
                        "Device token %s is unregistered. "
                        "Deactivating it.",
                        device.id,
                    )

                except FirebaseError:
                    failed_count += 1

                    logger.exception(
                        "FCM delivery failed for device token %s.",
                        device.id,
                    )

            if tokens_deactivated:
                await db.commit()

            logger.info(
                "Ride %s dispatch completed. Sent: %s, Failed: %s, "
                "Tokens deactivated: %s",
                ride_id,
                sent_count,
                failed_count,
                tokens_deactivated,
            )

        except Exception:
            await db.rollback()
            logger.exception(
                "Ride dispatch failed for ride %s.",
                ride_id,
            )
