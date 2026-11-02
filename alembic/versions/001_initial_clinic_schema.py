"""initial clinic schema

Revision ID: 001_initial_clinic_schema
Revises: bf0701f3d35a
Create Date: 2026-10-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = "001_initial_clinic_schema"
down_revision: Union[str, Sequence[str], None] = "bf0701f3d35a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The btree_gist extension is required by the exclusion constraint on
    # appointments (doctor_id equality + tstzrange overlap).
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    bind = op.get_bind()
    inspector = inspect(bind) if not context.is_offline_mode() else None
    if context.is_offline_mode():
        op.execute(
            """
            DO $$
            BEGIN
                IF to_regclass('users') IS NULL THEN
                    CREATE TABLE users (
                        id SERIAL PRIMARY KEY,
                        email VARCHAR NOT NULL,
                        hashed_password VARCHAR NOT NULL,
                        role VARCHAR NOT NULL DEFAULT 'patient',
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
                    );
                ELSE
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS
                        role VARCHAR NOT NULL DEFAULT 'patient';
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS
                        is_active BOOLEAN NOT NULL DEFAULT TRUE;
                END IF;
            END
            $$;
            """
        )
    elif not inspector.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(), nullable=False),
            sa.Column("hashed_password", sa.String(), nullable=False),
            sa.Column("role", sa.String(), nullable=False, server_default="patient"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    else:
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        if "role" not in user_columns:
            op.add_column(
                "users",
                sa.Column("role", sa.String(), nullable=False, server_default="patient"),
            )
        if "is_active" not in user_columns:
            op.add_column(
                "users",
                sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            )

    op.create_table(
        "doctor_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("specialization", sa.String(), nullable=False),
        sa.Column("license_number", sa.String(), nullable=True),
        sa.Column("bio", sa.String(), nullable=True),
        sa.Column("consultation_fee", sa.Numeric(10, 2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
    )

    op.create_table(
        "doctor_availabilities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("doctor_id", "day_of_week", name="uq_doctor_availability_weekday"),
        sa.CheckConstraint("day_of_week BETWEEN 0 AND 6", name="availability_valid_weekday"),
        sa.CheckConstraint("end_time > start_time", name="availability_end_after_start"),
    )

    op.create_table(
        "blocked_periods",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("ends_at > starts_at", name="blocked_period_end_after_start"),
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column(
            "patient_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.String(),
            nullable=False,
            server_default="scheduled",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
        sa.CheckConstraint("ends_at > starts_at", name="appointments_ends_after_starts"),
        sa.CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'completed')",
            name="appointments_valid_status",
        ),
        # Concurrency-safe double-booking prevention: no two SCHEDULED
        # appointments for the same doctor may overlap in time. PostgreSQL
        # enforces this atomically inside every INSERT/UPDATE, so two
        # concurrent requests for the same slot cannot both succeed.
        postgresql.ExcludeConstraint(
            ("doctor_id", "="),
            (sa.func.tstzrange(sa.column("starts_at"), sa.column("ends_at")), "&&"),
            name="appointments_no_overlap",
            where=sa.text("status = 'scheduled'"),
        ),
        postgresql.ExcludeConstraint(
            ("patient_id", "="),
            (sa.func.tstzrange(sa.column("starts_at"), sa.column("ends_at")), "&&"),
            name="patient_appointments_no_overlap",
            where=sa.text("status = 'scheduled'"),
        ),
    )

    for table, index_name, columns, unique in (
        ("users", "ix_users_email", ["email"], True),
        ("users", "ix_users_role", ["role"], False),
        ("doctor_profiles", "ix_doctor_profiles_user_id", ["user_id"], True),
        ("doctor_availabilities", "ix_doctor_availabilities_doctor_id", ["doctor_id"], False),
        ("doctor_availabilities", "ix_doctor_availabilities_day_of_week", ["day_of_week"], False),
        ("blocked_periods", "ix_blocked_periods_doctor_id", ["doctor_id"], False),
        ("appointments", "ix_appointments_doctor_id", ["doctor_id"], False),
        ("appointments", "ix_appointments_patient_id", ["patient_id"], False),
        ("appointments", "ix_appointments_starts_at", ["starts_at"], False),
        ("appointments", "ix_appointments_status", ["status"], False),
    ):
        existing = (
            {index["name"] for index in inspect(op.get_bind()).get_indexes(table)}
            if not context.is_offline_mode()
            else set()
        )
        if context.is_offline_mode() or index_name not in existing:
            op.create_index(index_name, table, columns, unique=unique)


def downgrade() -> None:
    op.drop_table("appointments")
    op.drop_table("blocked_periods")
    op.drop_table("doctor_availabilities")
    op.drop_table("doctor_profiles")
    # Keep user accounts and role data intact when rolling back clinic tables.
