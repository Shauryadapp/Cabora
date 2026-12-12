
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.driver import Driver
from app.models.rating import Rating
from app.models.ride import Ride
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.ratings import RatingCreate, RatingResponse


router = APIRouter(
    prefix="/ratings",
    tags=["Ratings & Reviews"],
)


@router.post(
    "/",
    response_model=RatingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_rating(
    rating_data: RatingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Find the ride being rated
    result = await db.execute(
        select(Ride).where(Ride.id == rating_data.ride_id)
    )
    ride = result.scalar_one_or_none()

    if not ride:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ride not found.",
        )

    # Ratings are allowed only after ride completion
    if ride.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can rate only completed rides.",
        )

    # Identify the other participant in the ride
    if current_user.id == ride.customer_id:
        # Customer is rating the assigned driver
        if ride.driver_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This ride has no assigned driver.",
            )

        driver_result = await db.execute(
            select(Driver).where(Driver.id == ride.driver_id)
        )
        driver = driver_result.scalar_one_or_none()

        if not driver:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Driver record not found.",
            )

        expected_rated_user_id = driver.user_id

    else:
        # Check whether the logged-in user is the assigned driver
        driver_result = await db.execute(
            select(Driver).where(
                Driver.user_id == current_user.id,
                Driver.id == ride.driver_id,
            )
        )
        driver = driver_result.scalar_one_or_none()

        if not driver:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a participant in this ride.",
            )

        # Driver is rating the customer
        expected_rated_user_id = ride.customer_id

    # The user cannot choose an unrelated person to rate
    if rating_data.rated_user_id != expected_rated_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can rate only the other participant of this ride.",
        )

    # Prevent self-rating
    if current_user.id == rating_data.rated_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot rate yourself.",
        )

    # Check whether this user has already rated this ride
    existing_result = await db.execute(
        select(Rating).where(
            Rating.ride_id == ride.id,
            Rating.rater_id == current_user.id,
        )
    )
    existing_rating = existing_result.scalar_one_or_none()

    if existing_rating:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already rated this ride.",
        )

    new_rating = Rating(
        ride_id=ride.id,
        rater_id=current_user.id,
        rated_user_id=rating_data.rated_user_id,
        rating=rating_data.rating,
        review=rating_data.review,
    )

    db.add(new_rating)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already rated this ride.",
        )

    await db.refresh(new_rating)

    return new_rating


@router.get(
    "/my-ratings",
    response_model=list[RatingResponse],
)
async def get_my_ratings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Rating)
        .where(Rating.rated_user_id == current_user.id)
        .order_by(Rating.created_at.desc())
    )

    return result.scalars().all()


@router.get(
    "/user/{user_id}",
    response_model=list[RatingResponse],
)
async def get_user_ratings(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Rating)
        .where(Rating.rated_user_id == user_id)
        .order_by(Rating.created_at.desc())
    )

    return result.scalars().all()
