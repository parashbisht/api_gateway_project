from sqlalchemy import (
    CheckConstraint,
    Column,
    Integer,
    DateTime,
    ForeignKey,
    Time,
    func,
)
from sqlalchemy.orm import relationship
from sqlalchemy.schema import UniqueConstraint
from app.db.base import Base


class DoctorAvailability(Base):
    """A doctor's recurring weekly working hours for one weekday."""

    __tablename__ = "doctor_availabilities"

    id = Column(Integer, primary_key=True)
    doctor_id = Column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    # 0 = Monday, 6 = Sunday
    day_of_week = Column(Integer, nullable=False, index=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "doctor_id", "day_of_week", name="uq_doctor_availability_weekday"
        ),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="availability_valid_weekday"),
        CheckConstraint("end_time > start_time", name="availability_end_after_start"),
    )

    doctor = relationship("User", back_populates="availabilities")
