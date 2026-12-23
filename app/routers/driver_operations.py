
import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.driver import Driver
from app.models.driver_location import DriverLocation
from app.models.ride import Ride
from app.models.rating import Rating
from app.models.user import User
from app.models.vehicle import Vehicle
from app.routers.auth import get_current_user
from app.schemas.driver_operations import (
    AvailableRideResponse,
    DriverEarningsResponse,
    DriverLocationRequest,
    DriverLocationResponse,
    DriverOnlineResponse,
    DriverRideHistoryResponse,
)
from app.schemas.ride import RideResponse, RideCancelRequest
from app.services.ride_dispatch import dispatch_ride_request
from app.services.realtime import ride_connection_manager
from app.services.notification_service import create_notification


driver_router = APIRouter(
    prefix="/drivers/self",
    tags=["Driver Operations"],
)

driver_rides_router = APIRouter(
    prefix="/driver-rides",
    tags=["Driver Rides"],
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


ACTIVE_RIDE_STATUSES = {
    "accepted",
    "driver_arrived",
    "started",
}


async def get_driver(
    user: User,
    db: AsyncSession,
) -> Driver:
    if user.role != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can use this endpoint.",
        )

    result = await db.execute(
        select(Driver).where(Driver.user_id == user.id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )

    if driver.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your driver account is not approved.",
        )

    return driver


async def get_driver_for_read(
    user: User,
    db: AsyncSession,
) -> Driver:
    if user.role != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can access this endpoint.",
        )

    result = await db.execute(
        select(Driver).where(Driver.user_id == user.id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )

    return driver



async def get_active_vehicle(
    driver_id: int,
    db: AsyncSession,
) -> Vehicle:
    result = await db.execute(
        select(Vehicle).where(
            Vehicle.driver_id == driver_id,
            Vehicle.is_active.is_(True),
        )
    )
    vehicles = result.scalars().all()

    if not vehicles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You need an approved active vehicle.",
        )

    if len(vehicles) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Multiple active vehicles found. Please contact support to resolve your vehicle selection.",
        )

    return vehicles[0]



def calculate_distance_km(
    latitude1: float,
    longitude1: float,
    latitude2: float,
    longitude2: float,
) -> float:
    earth_radius_km = 6371.0

    lat1 = math.radians(latitude1)
    lat2 = math.radians(latitude2)

    lat_difference = math.radians(latitude2 - latitude1)
    lon_difference = math.radians(longitude2 - longitude1)

    value = (
        math.sin(lat_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(lon_difference / 2) ** 2
    )

    value = min(1.0, max(0.0, value))

    return 2 * earth_radius_km * math.asin(math.sqrt(value))



@driver_rides_router.get(
    "/current",
    response_model=RideResponse | None,
)
async def get_current_driver_ride(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_for_read(current_user, db)

    result = await db.execute(
        select(Ride)
        .where(
            Ride.driver_id == driver.id,
            Ride.status.in_(ACTIVE_RIDE_STATUSES),
        )
        .order_by(Ride.updated_at.desc())
        .limit(1)
    )

    return result.scalar_one_or_none()


@driver_router.get(
    "/earnings",
    response_model=DriverEarningsResponse,
)
async def get_driver_earnings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_for_read(current_user, db)

    now = utc_now()
    today_start = datetime(
        now.year, now.month, now.day,
        tzinfo=timezone.utc,
    )
    month_start = datetime(
        now.year, now.month, 1,
        tzinfo=timezone.utc,
    )

    result = await db.execute(
        select(
            func.coalesce(func.sum(Ride.final_fare), 0.0),
            func.count(Ride.id),
            func.coalesce(
                func.sum(
                    case(
                        (
                            Ride.completed_at >= today_start,
                            Ride.final_fare,
                        ),
                        else_=0.0,
                    )
                ),
                0.0,
            ),
            func.sum(
                case(
                    (Ride.completed_at >= today_start, 1),
                    else_=0,
                )
            ),
            func.coalesce(
                func.sum(
                    case(
                        (
                            Ride.completed_at >= month_start,
                            Ride.final_fare,
                        ),
                        else_=0.0,
                    )
                ),
                0.0,
            ),
            func.sum(
                case(
                    (Ride.completed_at >= month_start, 1),
                    else_=0,
                )
            ),
        ).where(
            Ride.driver_id == driver.id,
            Ride.status == "completed",
            Ride.payment_status == "paid",
            Ride.completed_at.is_not(None),
        )
    )

    (
        total_earnings,
        total_paid_rides,
        today_earnings,
        today_paid_rides,
        monthly_earnings,
        monthly_paid_rides,
    ) = result.one()

    return DriverEarningsResponse(
        total_earnings=round(float(total_earnings), 2),
        total_paid_rides=total_paid_rides,
        today_earnings=round(float(today_earnings), 2),
        today_paid_rides=today_paid_rides,
        monthly_earnings=round(float(monthly_earnings), 2),
        monthly_paid_rides=monthly_paid_rides,
    )


@driver_router.post("/online", response_model=DriverOnlineResponse)
async def go_online(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)
    await get_active_vehicle(driver.id, db)

    driver.is_online = True

    await db.commit()
    await db.refresh(driver)

    return DriverOnlineResponse(
        driver_id=driver.id,
        is_online=True,
        message="You are now online.",
    )


@driver_router.post("/offline", response_model=DriverOnlineResponse)
async def go_offline(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    driver.is_online = False

    await db.commit()
    await db.refresh(driver)

    return DriverOnlineResponse(
        driver_id=driver.id,
        is_online=False,
        message="You are now offline.",
    )


@driver_router.put("/location", response_model=DriverLocationResponse)
async def update_location(
    data: DriverLocationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    if not driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Go online before updating your location.",
        )

    result = await db.execute(
        select(DriverLocation).where(
            DriverLocation.driver_id == driver.id
        )
    )
    location = result.scalar_one_or_none()

    if location is None:
        location = DriverLocation(
            driver_id=driver.id,
            latitude=data.latitude,
            longitude=data.longitude,
        )
        db.add(location)
    else:
        location.latitude = data.latitude
        location.longitude = data.longitude
        location.updated_at = utc_now()

    await db.commit()
    await db.refresh(location)

    active_rides_result = await db.execute(
        select(Ride).where(
            Ride.driver_id == driver.id,
            Ride.status.in_(ACTIVE_RIDE_STATUSES),
        )
    )
    active_rides = active_rides_result.scalars().all()

    location_event = {
        "event": "driver.location",
        "driver_id": driver.id,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "updated_at": location.updated_at.isoformat(),
    }

    for ride in active_rides:
        await ride_connection_manager.broadcast(
            ride.id,
            {
                **location_event,
                "ride_id": ride.id,
            },
        )

    return location


@driver_rides_router.get(
    "/available",
    response_model=list[AvailableRideResponse],
)
async def get_available_rides(
    radius_km: float = Query(default=10, gt=0, le=50),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    if not driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Go online to view available rides.",
        )

    vehicle = await get_active_vehicle(driver.id, db)

    active_ride_result = await db.execute(
        select(Ride.id).where(
            Ride.driver_id == driver.id,
            Ride.status.in_(ACTIVE_RIDE_STATUSES),
        )
    )

    if active_ride_result.scalar_one_or_none() is not None:
        return []

    location_result = await db.execute(
        select(DriverLocation).where(
            DriverLocation.driver_id == driver.id
        )
    )
    location = location_result.scalar_one_or_none()

    if location is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Update your location before searching for rides.",
        )

    customer_average_rating = (
        select(func.avg(Rating.rating))
        .where(Rating.rated_user_id == Ride.customer_id)
        .correlate(Ride)
        .scalar_subquery()
    )

    ride_result = await db.execute(
        select(
            Ride,
            User.full_name,
            customer_average_rating.label("customer_average_rating"),
        )
        .join(User, User.id == Ride.customer_id)
        .where(
            Ride.status == "searching",
            Ride.category_id == vehicle.category_id,
            Ride.driver_id.is_(None),
            or_(
                 Ride.last_cancelled_driver_id.is_(None),
                 Ride.last_cancelled_driver_id != driver.id,
            ),
        )
        .order_by(Ride.created_at.asc())
        .limit(500)
    )

    ride_rows = ride_result.all()
    nearby_rides = []

    for ride, customer_name, average_rating in ride_rows:
        distance = calculate_distance_km(
            location.latitude,
            location.longitude,
            ride.pickup_latitude,
            ride.pickup_longitude,
        )

        if distance <= radius_km:
            nearby_rides.append(
                AvailableRideResponse(
                    id=ride.id,
                    customer_name=customer_name,
                    customer_average_rating=(
                        round(float(average_rating), 2)
                        if average_rating is not None
                        else None
                    ),
                    category_id=ride.category_id,
                    pickup_address=ride.pickup_address,
                    pickup_latitude=ride.pickup_latitude,
                    pickup_longitude=ride.pickup_longitude,
                    dropoff_address=ride.dropoff_address,
                    estimated_distance_km=ride.estimated_distance_km,
                    estimated_duration_minutes=ride.estimated_duration_minutes,
                    estimated_fare=ride.estimated_fare,
                    payment_method=ride.payment_method,
                    created_at=ride.created_at,
                    distance_from_driver_km=round(distance, 2),
                )
            )

    nearby_rides.sort(
        key=lambda ride: ride.distance_from_driver_km
    )

    return nearby_rides[:limit]


@driver_rides_router.post(
    "/{ride_id}/accept",
    response_model=RideResponse,
)
async def accept_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    if not driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Go online before accepting a ride.",
        )

    vehicle = await get_active_vehicle(driver.id, db)

    # Serialize acceptance attempts for this driver on databases that support
    # row-level locks (such as PostgreSQL). SQLite ignores FOR UPDATE.
    await db.execute(
        select(Driver)
        .where(Driver.id == driver.id)
        .with_for_update()
    )

    active_ride_result = await db.execute(
        select(Ride.id).where(
            Ride.driver_id == driver.id,
            Ride.status.in_(ACTIVE_RIDE_STATUSES),
        )
    )

    if active_ride_result.scalar_one_or_none() is not None:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active ride. Complete it before accepting another.",
        )

    # Also enforce the active-ride rule in the acceptance UPDATE itself.
    # This is an additional guard against concurrent acceptance requests.
    active_ride_exists = select(Ride.id).where(
        Ride.driver_id == driver.id,
        Ride.status.in_(ACTIVE_RIDE_STATUSES),
    ).exists()

    result = await db.execute(
        update(Ride)
        .where(
            Ride.id == ride_id,
            Ride.status == "searching",
            Ride.driver_id.is_(None),
            Ride.category_id == vehicle.category_id,
            ~active_ride_exists,
        )
        .values(
            driver_id=driver.id,
            vehicle_id=vehicle.id,
            status="accepted",
            accepted_at=utc_now(),
            updated_at=utc_now(),
        )
        .execution_options(synchronize_session=False)
    )

    if result.rowcount != 1:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ride is unavailable or does not match your vehicle.",
        )

    await db.commit()

    ride_result = await db.execute(
        select(Ride).where(Ride.id == ride_id)
    )
    ride = ride_result.scalar_one()

    await ride_connection_manager.broadcast(
        ride_id,
        {
            "event": "ride.accepted",
            "ride_id": ride.id,
            "status": ride.status,
            "customer_id": ride.customer_id,
            "driver_id": ride.driver_id,
        },
    )

    await create_notification(
    db=db,
    user_id=ride.customer_id,
    title="Driver Assigned",
    body="A driver has accepted your ride request.",
    data={
        "event": "ride.accepted",
        "ride_id": str(ride.id),
        "driver_id": str(driver.id),
      },
    )

    return ride


async def update_assigned_ride(
    ride_id: int,
    driver_id: int,
    expected_status: str,
    new_status: str,
    db: AsyncSession,
) -> Ride:
    result = await db.execute(
        select(Ride).where(
            Ride.id == ride_id,
            Ride.driver_id == driver_id,
        )
    )
    ride = result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned ride not found.",
        )

    if ride.status != expected_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ride must be in '{expected_status}' status.",
        )

    ride.status = new_status
    ride.updated_at = utc_now()

    if new_status == "driver_arrived":
        pass
    elif new_status == "started":
        ride.started_at = utc_now()
    elif new_status == "completed":
        ride.completed_at = utc_now()
        ride.final_fare = ride.estimated_fare

    await db.commit()
    await db.refresh(ride)

    event_names = {
        "driver_arrived": "ride.driver_arrived",
        "started": "ride.started",
        "completed": "ride.completed",
    }

    await ride_connection_manager.broadcast(
        ride_id,
        {
            "event": event_names[new_status],
            "ride_id": ride.id,
            "status": ride.status,
            "customer_id": ride.customer_id,
            "driver_id": ride.driver_id,
        },
    )

    notification_details = {
    "driver_arrived": (
        "Driver Arrived",
        "Your driver has arrived at the pickup location.",
    ),
    "started": (
        "Ride Started",
        "Your ride has started. Enjoy your journey!",
    ),
    "completed": (
        "Ride Completed",
        "Your ride has been completed.",
    ),
}

    title, body = notification_details[new_status]

    await create_notification(
        db=db,
        user_id=ride.customer_id,
        title=title,
        body=body,
        data={
        "event": event_names[new_status],
        "ride_id": str(ride.id),
        "driver_id": str(driver_id),
       },
   )

    return ride

@driver_rides_router.post(
    "/{ride_id}/cancel",
    response_model=RideResponse,
)
async def cancel_assigned_ride(
    ride_id: int,
    data: RideCancelRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    result = await db.execute(
        update(Ride)
        .where(
            Ride.id == ride_id,
            Ride.driver_id == driver.id,
            Ride.status.in_({"accepted", "driver_arrived"}),
        )
        .values(
            driver_id=None,
            vehicle_id=None,
            status="searching",
            cancellation_reason=data.reason,
            last_cancelled_driver_id=driver.id,
            accepted_at=None,
            updated_at=utc_now(),
        )
        .execution_options(synchronize_session=False)
    )

    if result.rowcount != 1:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Ride cannot be cancelled. "
                "It may not be assigned to you or may already have started."
            ),
        )

    await db.commit()

    ride_result = await db.execute(
        select(Ride).where(Ride.id == ride_id)
    )
    ride = ride_result.scalar_one()

    await ride_connection_manager.broadcast(
        ride_id,
        {
            "event": "ride.reassigned",
            "ride_id": ride.id,
            "status": ride.status,
            "customer_id": ride.customer_id,
            "driver_id": None,
            "previous_driver_id": driver.id,
            "cancellation_reason": data.reason,
        },
    )

    await create_notification(
        db=db,
        user_id=ride.customer_id,
        title="Driver Cancelled",
        body="Your driver cancelled the ride. We are finding another driver.",
        data={
        "event": "ride.reassigned",
        "ride_id": str(ride.id),
        "previous_driver_id": str(driver.id),
        },
    )

    await dispatch_ride_request(
        ride_id,
        excluded_driver_ids={driver.id},
    )

    return ride

@driver_rides_router.post(
    "/{ride_id}/arrive",
    response_model=RideResponse,
)
async def driver_arrived(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    return await update_assigned_ride(
        ride_id,
        driver.id,
        "accepted",
        "driver_arrived",
        db,
    )


@driver_rides_router.post(
    "/{ride_id}/start",
    response_model=RideResponse,
)
async def start_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    return await update_assigned_ride(
        ride_id,
        driver.id,
        "driver_arrived",
        "started",
        db,
    )


@driver_rides_router.post(
    "/{ride_id}/complete",
    response_model=RideResponse,
)
async def complete_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    return await update_assigned_ride(
        ride_id,
        driver.id,
        "started",
        "completed",
        db,
    )



@driver_rides_router.post(
    "/{ride_id}/cash-payment/confirm",
    response_model=RideResponse,
)
async def confirm_cash_payment(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver(current_user, db)

    result = await db.execute(
        update(Ride)
        .where(
            Ride.id == ride_id,
            Ride.driver_id == driver.id,
            Ride.status == "completed",
            Ride.payment_method == "cash",
            Ride.payment_status == "pending",
        )
        .values(
            payment_status="paid",
            updated_at=utc_now(),
        )
        .execution_options(synchronize_session=False)
    )

    if result.rowcount != 1:
        await db.rollback()

        ride_result = await db.execute(
            select(Ride).where(
                Ride.id == ride_id,
                Ride.driver_id == driver.id,
            )
        )
        ride = ride_result.scalar_one_or_none()

        if ride is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ride not found.",
            )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cash payment cannot be confirmed. "
                "The ride must be completed, use cash, "
                "and have a pending payment."
            ),
        )

    await db.commit()

    ride_result = await db.execute(
        select(Ride).where(Ride.id == ride_id)
    )
    ride = ride_result.scalar_one()

    await ride_connection_manager.broadcast(
        ride_id,
        {
            "event": "ride.payment_updated",
            "ride_id": ride.id,
            "payment_method": ride.payment_method,
            "payment_status": ride.payment_status,
            "final_fare": ride.final_fare,
        },
    )

    return ride


@driver_rides_router.get(
    "",
    response_model=DriverRideHistoryResponse,
)
async def get_driver_ride_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_for_read(current_user, db)

    total_result = await db.execute(
        select(func.count(Ride.id)).where(
            Ride.driver_id == driver.id
        )
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(Ride)
        .where(Ride.driver_id == driver.id)
        .order_by(Ride.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    rides = result.scalars().all()

    return DriverRideHistoryResponse(
        items=rides,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )

