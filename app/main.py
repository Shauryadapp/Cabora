
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import engine
from app.routers.auth import router as auth_router
from app.routers.drivers import router as drivers_router
from app.routers.admin import router as admin_router
from app.routers.rides import router as rides_router
from app.routers.driver_operations import (
    driver_router,
    driver_rides_router,
)
from app.routers.websocket import router as websocket_router
from app.routers.notifications import router as notifications_router
from app.routers import ratings



@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Backend API for our ride-hailing application.",
    lifespan=lifespan,
    root_path="/taxi",

)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(drivers_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(rides_router, prefix="/api/v1")
app.include_router(driver_router, prefix="/api/v1")
app.include_router(driver_rides_router, prefix="/api/v1")
app.include_router(websocket_router)
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(   ratings.router,  prefix="/api/v1")

@app.get("/")
async def root():
    return {
        "message": "Taxi App API is running",
        "status": "success",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
