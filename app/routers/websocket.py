
import logging

import jwt

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.security import decode_token
from app.database import SessionLocal
from app.models.driver import Driver
from app.models.ride import Ride
from app.models.user import User
from app.services.realtime import ride_connection_manager


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Real-time"])


@router.websocket("/ws/rides/{ride_id}")
async def ride_websocket(
    websocket: WebSocket,
    ride_id: int,
    token: str = Query(...),
):
    try:
        payload = decode_token(token)

        if payload.get("type") != "access":
            await websocket.close(code=1008)
            return

        subject = payload.get("sub")

        if not isinstance(subject, (str, int)) or isinstance(subject, bool):
            await websocket.close(code=1008)
            return

        user_id = int(subject)

        if user_id <= 0:
            await websocket.close(code=1008)
            return

    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        await websocket.close(code=1008)
        return

    async with SessionLocal() as db:
        user = await db.get(User, user_id)

        if user is None or not user.is_active:
            await websocket.close(code=1008)
            return

        ride_result = await db.execute(
            select(Ride).where(Ride.id == ride_id)
        )
        ride = ride_result.scalar_one_or_none()

        if ride is None:
            await websocket.close(code=1008)
            return

        authorized = ride.customer_id == user.id

        if user.role == "driver":
            driver_result = await db.execute(
                select(Driver).where(Driver.user_id == user.id)
            )
            driver = driver_result.scalar_one_or_none()

            if driver is not None and ride.driver_id == driver.id:
                authorized = True

        if not authorized:
            logger.warning(
                "WebSocket authorization failed for user_id=%s ride_id=%s",
                user.id,
                ride_id,
            )
            await websocket.close(code=1008)
            return

        initial_status = ride.status

    await ride_connection_manager.connect(ride_id, websocket)

    try:
        await websocket.send_json(
            {
                "event": "connection.ready",
                "ride_id": ride_id,
                "status": initial_status,
            }
        )

        while True:
            message = await websocket.receive_text()

            if message == "ping":
                await websocket.send_json(
                    {
                        "event": "pong",
                        "ride_id": ride_id,
                    }
                )

    except WebSocketDisconnect:
        pass

    finally:
        await ride_connection_manager.disconnect(
            ride_id,
            websocket,
        )
