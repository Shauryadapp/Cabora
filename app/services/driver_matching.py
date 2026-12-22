
import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.driver_location import DriverLocation
from app.models.ride import Ride
from app.models.vehicle import Vehicle


ACTIVE_RIDE_STATUSES = {
    "accepted",
    "driver_arrived",
    "started",
}


def calculate_distance_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the distance between two GPS coordinates
    using the Haversine formula.
    """

    earth_radius_km = 6371.0

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    latitude_difference = lat2 - lat1
    longitude_difference = lon2 - lon1

    a = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(longitude_difference / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a),
    )

    return earth_radius_km * c


async def find_nearby_drivers(
    db: AsyncSession,
    pickup_latitude: float,
    pickup_longitude: float,
    category_id: int,
    radius_km: float = 20.0,
    excluded_driver_ids: set[int] | None = None,
) -> list[dict]:
    """
    Find eligible drivers near a ride's pickup location.

    This function only finds candidates.
    It does not assign a driver or modify the ride.
    """

    # Drivers who are already handling an active ride
    busy_driver_ids = (
        select(Ride.driver_id)
        .where(
            Ride.driver_id.is_not(None),
            Ride.status.in_(ACTIVE_RIDE_STATUSES),
        )
    )

    # Find online, approved drivers with an active vehicle
    # matching the requested category and a known location.
    query = (
        select(Driver, DriverLocation, Vehicle)
        .join(
            DriverLocation,
            DriverLocation.driver_id == Driver.id,
        )
        .join(
            Vehicle,
            Vehicle.driver_id == Driver.id,
        )
        .where(
            Driver.is_online.is_(True),
            Driver.approval_status == "approved",
            Vehicle.is_active.is_(True),
            Vehicle.category_id == category_id,
            Driver.id.not_in(busy_driver_ids),
        )
    )

    if excluded_driver_ids:
        query = query.where(
            Driver.id.not_in(excluded_driver_ids)
        )

    result = await db.execute(query)
    rows = result.all()

    nearby_drivers = []

    for driver, location, vehicle in rows:
        distance = calculate_distance_km(
            pickup_latitude,
            pickup_longitude,
            location.latitude,
            location.longitude,
        )

        if distance <= radius_km:
            nearby_drivers.append(
                {
                    "driver_id": driver.id,
                    "vehicle_id": vehicle.id,
                    "distance_km": round(distance, 2),
                }
            )

    # Nearest driver appears first
    nearby_drivers.sort(
        key=lambda item: item["distance_km"]
    )

    return nearby_drivers
