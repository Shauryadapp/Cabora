
"""Add driver, vehicle, document and category tables.

Revision ID: 44ddd5cf7eb5
Revises: a519d11baa7e
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "44ddd5cf7eb5"
down_revision: Union[str, Sequence[str], None] = "a519d11baa7e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vehicle_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("base_fare", sa.Float(), nullable=False),
        sa.Column("per_km_rate", sa.Float(), nullable=False),
        sa.Column("per_minute_rate", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(
        "ix_vehicle_categories_id",
        "vehicle_categories",
        ["id"],
    )
    op.create_index(
        "ix_vehicle_categories_name",
        "vehicle_categories",
        ["name"],
        unique=False,
    )

    op.create_table(
        "drivers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("license_number", sa.String(length=100), nullable=False),
        sa.Column("approval_status", sa.String(length=20), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
        sa.UniqueConstraint("license_number"),
    )
    op.create_index("ix_drivers_id", "drivers", ["id"])
    op.create_index("ix_drivers_user_id", "drivers", ["user_id"])
    op.create_index(
        "ix_drivers_license_number",
        "drivers",
        ["license_number"],
    )
    op.create_index(
        "ix_drivers_approval_status",
        "drivers",
        ["approval_status"],
    )

    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("driver_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("registration_number", sa.String(length=30), nullable=False),
        sa.Column("make", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("color", sa.String(length=40), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["driver_id"],
            ["drivers.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["vehicle_categories.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registration_number"),
    )
    op.create_index("ix_vehicles_id", "vehicles", ["id"])
    op.create_index("ix_vehicles_driver_id", "vehicles", ["driver_id"])
    op.create_index("ix_vehicles_category_id", "vehicles", ["category_id"])
    op.create_index(
        "ix_vehicles_registration_number",
        "vehicles",
        ["registration_number"],
    )

    op.create_table(
        "driver_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("driver_id", sa.Integer(), nullable=False),
        sa.Column("document_type", sa.String(length=50), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("verification_status", sa.String(length=20), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["driver_id"],
            ["drivers.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_driver_documents_id", "driver_documents", ["id"])
    op.create_index(
        "ix_driver_documents_driver_id",
        "driver_documents",
        ["driver_id"],
    )


def downgrade() -> None:
    op.drop_table("driver_documents")

    op.drop_index("ix_vehicles_registration_number", table_name="vehicles")
    op.drop_index("ix_vehicles_category_id", table_name="vehicles")
    op.drop_index("ix_vehicles_driver_id", table_name="vehicles")
    op.drop_index("ix_vehicles_id", table_name="vehicles")
    op.drop_table("vehicles")

    op.drop_index("ix_drivers_approval_status", table_name="drivers")
    op.drop_index("ix_drivers_license_number", table_name="drivers")
    op.drop_index("ix_drivers_user_id", table_name="drivers")
    op.drop_index("ix_drivers_id", table_name="drivers")
    op.drop_table("drivers")

    op.drop_index("ix_vehicle_categories_name", table_name="vehicle_categories")
    op.drop_index("ix_vehicle_categories_id", table_name="vehicle_categories")
    op.drop_table("vehicle_categories")
