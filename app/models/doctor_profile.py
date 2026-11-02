from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Numeric, func, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True
    )
    specialization = Column(String, nullable=False)
    license_number = Column(String, nullable=True)
    bio = Column(String, nullable=True)
    consultation_fee = Column(Numeric(10, 2), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    user = relationship("User", back_populates="doctor_profile")
