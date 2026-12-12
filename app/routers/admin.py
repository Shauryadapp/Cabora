from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.driver import Driver
from app.models.driver_document import DriverDocument
from app.models.vehicle import Vehicle
from app.schemas.admin import (
    AdminDriverResponse,
    DriverApprovalRequest,
    DocumentVerificationRequest,
    VehicleApprovalRequest,
)
from app.schemas.admin import AdminDocumentResponse, AdminVehicleResponse
from app.routers.auth import get_current_user

router = APIRouter(prefix="/admin", tags=["Admin"])


async def require_admin(
    current_user: User = Depends(get_current_user),
):
    if not current_user.is_active or current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


@router.get("/drivers", response_model=list[AdminDriverResponse])
async def get_drivers(
    approval_status: str = Query(default="pending"),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    allowed_statuses = {"pending", "approved", "rejected"}

    if approval_status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Invalid approval status")

    result = await db.execute(
        select(Driver).where(Driver.approval_status == approval_status)
    )
    return result.scalars().all()


@router.patch("/drivers/{driver_id}/approval", response_model=AdminDriverResponse)
async def update_driver_approval(
    driver_id: int,
    payload: DriverApprovalRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    result = await db.execute(
        select(Driver).where(Driver.id == driver_id)
    )
    driver = result.scalar_one_or_none()

    if driver is None:
        raise HTTPException(status_code=404, detail="Driver not found")

    driver.approval_status = payload.approval_status

    if payload.approval_status == "rejected":
        driver.is_online = False

    await db.commit()
    await db.refresh(driver)

    return driver


@router.get("/documents", response_model=list[AdminDocumentResponse])
async def get_documents(
    verification_status: str = Query(default="pending"),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    allowed_statuses = {"pending", "approved", "rejected"}

    if verification_status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Invalid verification status")

    result = await db.execute(
        select(DriverDocument).where(
            DriverDocument.verification_status == verification_status
        )
    )
    return result.scalars().all()


@router.patch(
    "/documents/{document_id}/verification",
    response_model=AdminDocumentResponse,
)
async def update_document_verification(
    document_id: int,
    payload: DocumentVerificationRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    result = await db.execute(
        select(DriverDocument).where(DriverDocument.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    document.verification_status = payload.verification_status

    await db.commit()
    await db.refresh(document)

    return document


@router.get("/vehicles", response_model=list[AdminVehicleResponse])
async def get_vehicles(
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = select(Vehicle)

    if is_active is not None:
        query = query.where(Vehicle.is_active == is_active)

    result = await db.execute(query)
    return result.scalars().all()


@router.patch("/vehicles/{vehicle_id}/approval", response_model=AdminVehicleResponse)
async def update_vehicle_approval(
    vehicle_id: int,
    payload: VehicleApprovalRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    result = await db.execute(
        select(Vehicle).where(Vehicle.id == vehicle_id)
    )
    vehicle = result.scalar_one_or_none()

    if vehicle is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    if payload.is_active:
        driver_result = await db.execute(
            select(Driver).where(Driver.id == vehicle.driver_id)
        )
        driver = driver_result.scalar_one_or_none()

        if driver is None or driver.approval_status != "approved":
            raise HTTPException(
                status_code=400,
                detail="The driver must be approved before activating the vehicle",
            )

        other_vehicles_result = await db.execute(
            select(Vehicle).where(
                Vehicle.driver_id == vehicle.driver_id,
                Vehicle.id != vehicle.id,
                Vehicle.is_active.is_(True),
            )
        )

        for other_vehicle in other_vehicles_result.scalars().all():
            other_vehicle.is_active = False

    vehicle.is_active = payload.is_active

    await db.commit()
    await db.refresh(vehicle)

    return vehicle
