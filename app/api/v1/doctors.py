from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.user import User
from app.models.doctor_profile import DoctorProfile
from app.schemas.doctor import (
    DoctorProfileCreate,
    DoctorProfileUpdate,
    DoctorProfileOut,
    DoctorOut,
)
from app.deps import require_doctor_or_admin

router = APIRouter(prefix="/api/v1/doctors", tags=["doctors"])


def _get_doctor_profile_or_404(db: Session, doctor_id: int) -> DoctorProfile:
    profile = (
        db.query(DoctorProfile)
        .options(joinedload(DoctorProfile.user))
        .join(User, DoctorProfile.user_id == User.id)
        .filter(DoctorProfile.user_id == doctor_id, User.role == "doctor")
        .first()
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return profile


def _doctor_out(profile: DoctorProfile) -> DoctorOut:
    data = DoctorProfileOut.model_validate(profile).model_dump()
    data.update(email=profile.user.email, role=profile.user.role)
    return DoctorOut.model_validate(data)


@router.get("", response_model=list[DoctorOut])
def list_doctors(db: Session = Depends(get_db)):
    profiles = (
        db.query(DoctorProfile)
        .options(joinedload(DoctorProfile.user))
        .join(User, DoctorProfile.user_id == User.id)
        .filter(User.role == "doctor", User.is_active == True, DoctorProfile.is_active == True)  # noqa: E712
        .all()
    )
    return [_doctor_out(profile) for profile in profiles]


@router.get("/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)):
    profile = _get_doctor_profile_or_404(db, doctor_id)
    if not profile.user.is_active or not profile.is_active:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return _doctor_out(profile)


@router.post("", response_model=DoctorProfileOut, status_code=status.HTTP_201_CREATED)
def create_doctor_profile(
    payload: DoctorProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_doctor_or_admin),
):
    target_user_id = payload.user_id or current_user.id
    if current_user.role != "admin" and target_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctors can only create their own profile",
        )

    target_user = db.query(User).filter(User.id == target_user_id).first()
    if target_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == "admin":
        if target_user.role not in {"patient", "doctor"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only patient accounts can be promoted to doctor",
            )
        target_user.role = "doctor"
    elif target_user.role != "doctor":
        raise HTTPException(status_code=403, detail="A doctor account is required")

    existing = (
        db.query(DoctorProfile).filter(DoctorProfile.user_id == target_user_id).first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor profile already exists",
        )

    profile = DoctorProfile(
        user_id=target_user_id,
        specialization=payload.specialization,
        license_number=payload.license_number,
        bio=payload.bio,
        consultation_fee=payload.consultation_fee,
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor profile already exists",
        )
    db.refresh(profile)
    return profile


@router.patch("/{doctor_id}", response_model=DoctorProfileOut)
def update_doctor_profile(
    doctor_id: int,
    payload: DoctorProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_doctor_or_admin),
):
    profile = _get_doctor_profile_or_404(db, doctor_id)

    is_owner = profile.user_id == current_user.id
    if current_user.role != "admin" and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own doctor profile",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile
