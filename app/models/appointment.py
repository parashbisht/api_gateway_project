from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    func,
    text,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy import func as sa_func
from sqlalchemy.orm import relationship
from app.db.base import Base


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    starts_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ends_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(
        String, nullable=False, default="scheduled", index=True
    )  # scheduled | cancelled | completed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="appointments_ends_after_starts"),
        CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'completed')",
            name="appointments_valid_status",
        ),
        # Concurrency-safe double-booking prevention: no two SCHEDULED
        # appointments for the same doctor may overlap in time. PostgreSQL
        # enforces this atomically inside every INSERT/UPDATE, so two
        # concurrent requests for the same slot cannot both succeed.
        ExcludeConstraint(
            (Column("doctor_id"), "="),
            (sa_func.tstzrange(Column("starts_at"), Column("ends_at")), "&&"),
            name="appointments_no_overlap",
            where=text("status = 'scheduled'"),
        ),
        ExcludeConstraint(
            (Column("patient_id"), "="),
            (sa_func.tstzrange(Column("starts_at"), Column("ends_at")), "&&"),
            name="patient_appointments_no_overlap",
            where=text("status = 'scheduled'"),
        ),
    )

    doctor = relationship("User", foreign_keys=[doctor_id], back_populates="appointments_as_doctor")
    patient = relationship("User", foreign_keys=[patient_id], back_populates="appointments_as_patient")
