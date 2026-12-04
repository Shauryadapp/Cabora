
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String, Float
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VehicleCategory(Base):
    __tablename__ = "vehicle_categories"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )

    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    base_fare: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    per_km_rate: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    per_minute_rate: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
