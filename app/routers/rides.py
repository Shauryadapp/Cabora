
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.driver import Driver
from app.models.driver_location import DriverLocation
from app.models.rating import Rating
from app.models.ride import Ride
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vehicle_category import VehicleCategory
from app.models.ride_message import RideMessage

from app.routers.auth import get_current_user

from app.schemas.ride import (
    FareEstimateRequest,
    FareEstimateResponse,
    RideCancelRequest,
    RideCreateRequest,
    RidePaymentResponse,
    RideResponse,
    RideTrackingDriver,
    RideTrackingLocation,
    RideTrackingPickup,
    RideTrackingResponse,
    RideTrackingVehicle,
    RideMessageCreate,
    RideMessageListResponse,
    RideMessageResponse,
)

from app.services.realtime import ride_connection_manager
from app.services.ride_dispatch import dispatch_ride_request

router = APIRouter(prefix="/rides", tags=["Rides"])


async def get_active_category(
    category_id: int,
    db: AsyncSession,
) -> VehicleCategory:
    result = await db.execute(
        select(VehicleCategory).where(
            VehicleCategory.id == category_id,
            VehicleCategory.is_active.is_(True),
        )
    )
    category = result.scalar_one_or_none()

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle category not found or inactive.",
        )

    return category


def calculate_fare(
    category: VehicleCategory,
    distance_km: float,
    duration_minutes: float,
) -> tuple[float, float, float, float]:
    base_fare = float(category.base_fare)
    distance_charge = distance_km * float(category.per_km_rate)
    time_charge = duration_minutes * float(category.per_minute_rate)
    total = round(base_fare + distance_charge + time_charge, 2)

    return (
        round(base_fare, 2),
        round(distance_charge, 2),
        round(time_charge, 2),
        total,
    )


def require_customer(user: User) -> None:
    if user.role != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customer accounts can use this endpoint.",
        )


async def get_authorized_ride(
    ride_id: int,
    current_user: User,
    db: AsyncSession,
) -> Ride:
    result = await db.execute(
        select(Ride).where(Ride.id == ride_id)
    )
    ride = result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    is_participant = ride.customer_id == current_user.id

    if not is_participant and current_user.role == "driver":
        driver_result = await db.execute(
            select(Driver.id).where(
                Driver.user_id == current_user.id,
                Driver.id == ride.driver_id,
            )
        )
        is_participant = driver_result.scalar_one_or_none() is not None

    if not is_participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    return ride


@router.post("/fare-estimate", response_model=FareEstimateResponse)
async def estimate_fare(
    data: FareEstimateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    category = await get_active_category(data.category_id, db)

    base, distance, time, total = calculate_fare(
        category,
        data.estimated_distance_km,
        data.estimated_duration_minutes,
    )

    return FareEstimateResponse(
        category_id=category.id,
        category_name=category.name,
        estimated_distance_km=data.estimated_distance_km,
        estimated_duration_minutes=data.estimated_duration_minutes,
        base_fare=base,
        distance_charge=distance,
        time_charge=time,
        estimated_fare=total,
    )


@router.post(
    "",
    response_model=RideResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_ride(
    data: RideCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    active_ride_result = await db.execute(
        select(Ride.id)
        .where(
            Ride.customer_id == current_user.id,
            Ride.status.in_([
                "searching",
                "accepted",
                "driver_arrived",
                "started",
            ]),
        )
        .limit(1)
    )

    if active_ride_result.scalar_one_or_none() is not None:
        raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="You already have an active ride. Please complete or cancel it before booking another ride.",
        )

    category = await get_active_category(data.category_id, db)

    _, _, _, total = calculate_fare(
        category,
        data.estimated_distance_km,
        data.estimated_duration_minutes,
    )

    ride = Ride(
        customer_id=current_user.id,
        category_id=category.id,
        pickup_address=data.pickup_address,
        pickup_latitude=data.pickup_latitude,
        pickup_longitude=data.pickup_longitude,
        dropoff_address=data.dropoff_address,
        dropoff_latitude=data.dropoff_latitude,
        dropoff_longitude=data.dropoff_longitude,
        estimated_distance_km=data.estimated_distance_km,
        estimated_duration_minutes=data.estimated_duration_minutes,
        estimated_fare=total,
        payment_method=data.payment_method,
        payment_status="pending",
        status="searching",
    )

    db.add(ride)
    await db.commit()
    await db.refresh(ride)

    background_tasks.add_task(dispatch_ride_request, ride.id)

    return ride


@router.get("", response_model=list[RideResponse])
async def get_my_rides(
    ride_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    query = select(Ride).where(Ride.customer_id == current_user.id)

    if ride_status is not None:
        allowed_statuses = {
            "searching",
            "accepted",
            "driver_arrived",
            "started",
            "completed",
            "cancelled",
        }

        if ride_status not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid ride status.",
            )

        query = query.where(Ride.status == ride_status)

    query = query.order_by(Ride.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()


@router.get(
    "/{ride_id}/tracking",
    response_model=RideTrackingResponse,
)
async def get_ride_tracking(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    ride_result = await db.execute(
        select(Ride).where(
            Ride.id == ride_id,
            Ride.customer_id == current_user.id,
        )
    )
    ride = ride_result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    driver_data: RideTrackingDriver | None = None
    vehicle_data: RideTrackingVehicle | None = None
    location_data: RideTrackingLocation | None = None

    if ride.driver_id is not None:
        driver_result = await db.execute(
            select(Driver).where(
                Driver.id == ride.driver_id
            )
        )
        driver = driver_result.scalar_one_or_none()

        if driver is not None:
            driver_user_result = await db.execute(
                select(User).where(
                    User.id == driver.user_id
                )
            )
            driver_user = driver_user_result.scalar_one_or_none()

            if driver_user is not None:
                average_rating_result = await db.execute(
                    select(func.avg(Rating.rating)).where(
                        Rating.rated_user_id == driver.user_id
                    )
                )
                average_rating = average_rating_result.scalar_one()

                driver_data = RideTrackingDriver(
                    driver_id=driver.id,
                    name=driver_user.full_name,
                    average_rating=(
                        round(float(average_rating), 2)
                        if average_rating is not None
                        else None
                    ),
                )

        if ride.vehicle_id is not None:
            vehicle_result = await db.execute(
                select(Vehicle).where(
                    Vehicle.id == ride.vehicle_id
                )
            )
            vehicle = vehicle_result.scalar_one_or_none()

            if vehicle is not None:
                category_result = await db.execute(
                    select(VehicleCategory).where(
                        VehicleCategory.id == vehicle.category_id
                    )
                )
                category = category_result.scalar_one_or_none()

                vehicle_data = RideTrackingVehicle(
                    vehicle_id=vehicle.id,
                    registration_number=vehicle.registration_number,
                    make=vehicle.make,
                    model=vehicle.model,
                    color=vehicle.color,
                    category=(
                        category.name
                        if category is not None
                        else None
                    ),
                )

        location_result = await db.execute(
            select(DriverLocation).where(
                DriverLocation.driver_id == ride.driver_id
            )
        )
        location = location_result.scalar_one_or_none()

        if location is not None:
            location_data = RideTrackingLocation(
                latitude=location.latitude,
                longitude=location.longitude,
                updated_at=location.updated_at,
            )

    return RideTrackingResponse(
        ride_id=ride.id,
        status=ride.status,
        pickup=RideTrackingPickup(
            address=ride.pickup_address,
            latitude=ride.pickup_latitude,
            longitude=ride.pickup_longitude,
        ),
        dropoff=RideTrackingPickup(
            address=ride.dropoff_address,
            latitude=ride.dropoff_latitude,
            longitude=ride.dropoff_longitude,
        ),
        driver=driver_data,
        vehicle=vehicle_data,
        driver_location=location_data,
        updated_at=ride.updated_at,
    )


@router.get(
    "/{ride_id}/payment",
    response_model=RidePaymentResponse,
)
async def get_ride_payment(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    result = await db.execute(
        select(Ride).where(
            Ride.id == ride_id,
            Ride.customer_id == current_user.id,
        )
    )

    ride = result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    return RidePaymentResponse(
        ride_id=ride.id,
        ride_status=ride.status,
        payment_method=ride.payment_method,
        payment_status=ride.payment_status,
        estimated_fare=ride.estimated_fare,
        final_fare=ride.final_fare,
    )

@router.get("/{ride_id}", response_model=RideResponse)
async def get_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    result = await db.execute(
        select(Ride).where(
            Ride.id == ride_id,
            Ride.customer_id == current_user.id,
        )
    )
    ride = result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    return ride


@router.patch("/{ride_id}/cancel", response_model=RideResponse)
async def cancel_ride(
    ride_id: int,
    data: RideCancelRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_customer(current_user)

    result = await db.execute(
        select(Ride).where(
            Ride.id == ride_id,
            Ride.customer_id == current_user.id,
        )
    )
    ride = result.scalar_one_or_none()

    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    if ride.status != "searching":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only rides waiting for a driver can be cancelled through this endpoint.",
        )

    ride.status = "cancelled"
    ride.cancellation_reason = data.reason
    ride.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(ride)

    await ride_connection_manager.broadcast(
        ride_id,
        {
            "event": "ride.cancelled",
            "ride_id": ride.id,
            "status": ride.status,
            "customer_id": ride.customer_id,
            "driver_id": ride.driver_id,
        },
    )

    return ride


@router.post(
    "/{ride_id}/messages",
    response_model=RideMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_ride_message(
    ride_id: int,
    data: RideMessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ride = await get_authorized_ride(
        ride_id,
        current_user,
        db,
    )

    if ride.status not in {"accepted", "driver_arrived", "started"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Messages can only be sent during an active assigned ride.",
        )

    message = RideMessage(
        ride_id=ride.id,
        sender_id=current_user.id,
        message=data.message,
    )

    db.add(message)
    await db.commit()
    await db.refresh(message)

    await ride_connection_manager.broadcast(
        ride.id,
        {
            "event": "ride.message",
            "ride_id": ride.id,
            "message": {
                "id": message.id,
                "sender_id": message.sender_id,
                "message": message.message,
                "created_at": message.created_at.isoformat(),
            },
        },
    )

    return message


@router.get(
    "/{ride_id}/messages",
    response_model=RideMessageListResponse,
)
async def get_ride_messages(
    ride_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ride = await get_authorized_ride(
        ride_id,
        current_user,
        db,
    )

    total_result = await db.execute(
        select(func.count(RideMessage.id)).where(
            RideMessage.ride_id == ride.id
        )
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(RideMessage)
        .where(RideMessage.ride_id == ride.id)
        .order_by(
            RideMessage.created_at.asc(),
            RideMessage.id.asc(),
        )
        .offset(offset)
        .limit(limit)
    )

    messages = result.scalars().all()

    return RideMessageListResponse(
        items=messages,
        total=total,
        limit=limit,
        offset=offset,
    )
