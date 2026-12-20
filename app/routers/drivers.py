from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.database import get_db
from app.models.driver import Driver
from app.models.user import User
from app.schemas.driver import (
    DriverRegisterRequest,
    DriverRegistrationResponse,
    DriverResponse,
    DriverDocumentResponse,
    DriverAddressesUpdateRequest,
)


from pathlib import Path

from fastapi import File, Form, UploadFile
from sqlalchemy import select

from app.models.driver_document import DriverDocument
from app.services.document_upload import save_driver_document
from app.routers.auth import get_current_user


from app.models.vehicle import Vehicle
from app.models.vehicle_category import VehicleCategory
from app.schemas.vehicle import VehicleRegisterRequest, VehicleResponse

router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.post(
    "/register",
    response_model=DriverRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_driver(
    data: DriverRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    # Create the shared user account.
    user = User(
        full_name=data.full_name,
        email=data.email,
        phone=data.phone,
        password_hash=hash_password(data.password),
        role="driver",
    )

    try:
        db.add(user)

        # Insert the user inside the current transaction.
        # This obtains user.id without committing the transaction.
        await db.flush()

        # Create the driver's separate profile.
        driver = Driver(
            user_id=user.id,
            license_number=data.license_number,
            approval_status="pending",
            is_online=False,
        )

        db.add(driver)

        # Save both records together.
        await db.commit()

        await db.refresh(driver)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "An account with that email or phone already exists, "
                "or the license number is already registered."
            ),
        )

    return DriverRegistrationResponse(
        message=(
            "Driver registration submitted successfully. "
            "Your account is awaiting approval."
        ),
        user_id=user.id,
        driver=DriverResponse.model_validate(driver),
    )


async def get_driver_profile(
    current_user: User,
    db: AsyncSession,
) -> Driver:
    if current_user.role != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can access this endpoint.",
        )

    result = await db.execute(
        select(Driver).where(Driver.user_id == current_user.id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )

    return driver


@router.get("/me", response_model=DriverResponse)
async def get_my_driver_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_driver_profile(current_user, db)


@router.patch("/me/addresses", response_model=DriverResponse)
async def update_my_driver_addresses(
    data: DriverAddressesUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_profile(current_user, db)

    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(driver, field, value)

    await db.commit()
    await db.refresh(driver)

    return driver


@router.get("/me/documents", response_model=list[DriverDocumentResponse])
async def get_my_driver_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_profile(current_user, db)

    result = await db.execute(
        select(DriverDocument)
        .where(DriverDocument.driver_id == driver.id)
        .order_by(DriverDocument.uploaded_at.desc())
    )

    return result.scalars().all()


@router.get("/me/vehicles", response_model=list[VehicleResponse])
async def get_my_vehicles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    driver = await get_driver_profile(current_user, db)

    result = await db.execute(
        select(Vehicle)
        .where(Vehicle.driver_id == driver.id)
        .order_by(Vehicle.created_at.desc())
    )

    return result.scalars().all()


@router.post(
    "/me/documents",
    response_model=DriverDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_driver_document(
    document_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Only authenticated driver accounts may upload documents.
    if current_user.role != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can upload driver documents.",
        )

    # Find the driver's own profile using their authenticated user ID.
    result = await db.execute(
        select(Driver).where(Driver.user_id == current_user.id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )

    document_type = document_type.strip().lower()

    allowed_document_types = {
        "driving_license",
        "identity_proof",
        "address_proof",
        "vehicle_registration",
        "vehicle_insurance",
    }

    if document_type not in allowed_document_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Unsupported document type.",
                "allowed_types": sorted(allowed_document_types),
            },
        )

    # Save the validated file.
    file_path = await save_driver_document(file)

    document = DriverDocument(
        driver_id=driver.id,
        document_type=document_type,
        file_path=file_path,
        verification_status="pending",
    )

    try:
        db.add(document)
        await db.commit()
        await db.refresh(document)
    except Exception:
        await db.rollback()

        # Avoid leaving an unreferenced file if database storage fails.
        Path(file_path).unlink(missing_ok=True)
        raise

    return document




@router.post(
    "/me/vehicles",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_vehicle(
    data: VehicleRegisterRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Only authenticated drivers can register vehicles.
    if current_user.role != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can register vehicles.",
        )

    # Resolve the driver's own profile from the access token.
    result = await db.execute(
        select(Driver).where(Driver.user_id == current_user.id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )

    # Ensure the selected vehicle category exists and is enabled.
    result = await db.execute(
        select(VehicleCategory).where(
            VehicleCategory.id == data.category_id,
            VehicleCategory.is_active.is_(True),
        )
    )
    category = result.scalar_one_or_none()

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected vehicle category does not exist or is inactive.",
        )

    vehicle = Vehicle(
        driver_id=driver.id,
        category_id=category.id,
        registration_number=data.registration_number,
        make=data.make,
        model=data.model,
        color=data.color,
        is_active=False,
    )

    try:
        db.add(vehicle)
        await db.commit()
        await db.refresh(vehicle)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This vehicle registration number is already registered.",
        )

    return vehicle


