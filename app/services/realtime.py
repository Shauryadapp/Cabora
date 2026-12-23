
import asyncio
import logging

from fastapi import WebSocket


logger = logging.getLogger(__name__)


class RideConnectionManager:
    def __init__(self):
        self.connections: dict[int, set[WebSocket]] = {}
        self.lock = asyncio.Lock()

    async def connect(self, ride_id: int, websocket: WebSocket) -> None:
        await websocket.accept()

        async with self.lock:
            self.connections.setdefault(ride_id, set()).add(websocket)

    async def disconnect(self, ride_id: int, websocket: WebSocket) -> None:
        async with self.lock:
            clients = self.connections.get(ride_id)

            if clients is None:
                return

            clients.discard(websocket)

            if not clients:
                self.connections.pop(ride_id, None)

    async def broadcast(self, ride_id: int, event: dict) -> None:
        async with self.lock:
            clients = list(self.connections.get(ride_id, set()))

        disconnected = []

        for websocket in clients:
            try:
                await websocket.send_json(event)
            except Exception:
                logger.exception(
                    "WebSocket broadcast failed for ride_id=%s",
                    ride_id,
                )
                disconnected.append(websocket)

        for websocket in disconnected:
            await self.disconnect(ride_id, websocket)


ride_connection_manager = RideConnectionManager()
