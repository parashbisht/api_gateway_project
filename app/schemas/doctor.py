from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DoctorProfileCreate(BaseModel):
    user_id: int | None = Field(default=None, gt=0)
    specialization: str = Field(min_length=1, max_length=200)
    license_number: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)
    consultation_fee: float | None = Field(default=None, ge=0)


class DoctorProfileUpdate(BaseModel):
    specialization: str | None = Field(default=None, min_length=1, max_length=200)
    license_number: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)
    consultation_fee: float | None = Field(default=None, ge=0)
    is_active: bool | None = None


class DoctorProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    specialization: str
    license_number: str | None
    bio: str | None
    consultation_fee: float | None
    is_active: bool
    created_at: datetime

class DoctorOut(DoctorProfileOut):
    email: str
    role: str
