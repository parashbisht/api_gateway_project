import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.user import User
from app.models.doctor_profile import DoctorProfile
from app.models.availability import DoctorAvailability
from app.models.blocked_period import BlockedPeriod
from app.models.appointment import Appointment
from app.schemas.appointment import AppointmentCreate, AppointmentOut, AppointmentReschedule
from app.deps import get_current_user, require_patient
from app.core.config import settings
from app.services.email_service import email_service

router = APIRouter(prefix="/api/v1/appointments", tags=["appointments"])
logger = logging.getLogger("clinic.appointments")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo(settings.CLINIC_TIMEZONE)).astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_doctor_profile(db: Session, doctor_id: int) -> DoctorProfile:
    profile = (
        db.query(DoctorProfile)
        .join(User, DoctorProfile.user_id == User.id)
        .filter(
            DoctorProfile.user_id == doctor_id,
            User.role == "doctor",
            User.is_active.is_(True),
            DoctorProfile.is_active.is_(True),
        )
        .first()
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return profile


def _slot_is_bookable(
    db: Session,
    doctor_id: int,
    starts_at: datetime,
    ends_at: datetime,
    exclude_appointment_id: int | None = None,
) -> bool:
    tz = ZoneInfo(settings.CLINIC_TIMEZONE)
    weekday = starts_at.astimezone(tz).weekday()

    availability = (
        db.query(DoctorAvailability)
        .filter(
            DoctorAvailability.doctor_id == doctor_id,
            DoctorAvailability.day_of_week == weekday,
        )
        .first()
    )
    if availability is None:
        return False

    local_start = starts_at.astimezone(tz)
    local_end = ends_at.astimezone(tz)
    if local_start.time() < availability.start_time or local_end.time() > availability.end_time:
        return False
    minutes_from_opening = (
        local_start.replace(tzinfo=None)
        - datetime.combine(local_start.date(), availability.start_time)
    ).total_seconds() / 60
    if (
        local_start.second
        or local_start.microsecond
        or minutes_from_opening % settings.APPOINTMENT_DURATION_MINUTES
    ):
        return False
    if local_start.date() != local_end.date():
        return False

    blocked = (
        db.query(BlockedPeriod)
        .filter(
            BlockedPeriod.doctor_id == doctor_id,
            BlockedPeriod.starts_at < ends_at,
            BlockedPeriod.ends_at > starts_at,
        )
        .all()
    )
    if any(b.starts_at < ends_at and b.ends_at > starts_at for b in blocked):
        return False

    query = db.query(Appointment).filter(
        Appointment.doctor_id == doctor_id,
        Appointment.status == "scheduled",
        Appointment.starts_at < ends_at,
        Appointment.ends_at > starts_at,
    )
    if exclude_appointment_id is not None:
        query = query.filter(Appointment.id != exclude_appointment_id)
    if query.first() is not None:
        return False

    return True


def _check_appointment_access(appointment: Appointment, current_user: User):
    if current_user.role == "admin":
        return
    if current_user.role == "doctor" and appointment.doctor_id == current_user.id:
        return
    if current_user.role == "patient" and appointment.patient_id == current_user.id:
        return
    raise HTTPException(status_code=403, detail="Not authorized for this appointment")


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_patient),
):
    _get_doctor_profile(db, payload.doctor_id)

    starts_at = _ensure_utc(payload.starts_at)
    ends_at = starts_at + timedelta(minutes=settings.APPOINTMENT_DURATION_MINUTES)

    now_utc = datetime.now(timezone.utc)
    if starts_at <= now_utc:
        raise HTTPException(status_code=400, detail="Appointment must be in the future")

    if not _slot_is_bookable(db, payload.doctor_id, starts_at, ends_at):
        raise HTTPException(
            status_code=409, detail="This slot is no longer available"
        )

    appointment = Appointment(
        doctor_id=payload.doctor_id,
        patient_id=current_user.id,
        starts_at=starts_at,
        ends_at=ends_at,
        status="scheduled",
    )
    db.add(appointment)
    try:
        db.commit()
        db.refresh(appointment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot is no longer available",
        )

    try:
        patient = db.query(User).filter(User.id == current_user.id).first()
        doctor = db.query(User).filter(User.id == payload.doctor_id).first()
        email_service.send_booking_confirmation(
            patient_email=patient.email,
            patient_name=patient.email,
            doctor_name=doctor.email,
            starts_at=starts_at.isoformat(),
            ends_at=ends_at.isoformat(),
        )
    except Exception:
        logger.exception("Failed to send booking email", extra={"appointment_id": appointment.id})

    return appointment
@router.get("/me", response_model=list[AppointmentOut])
def list_my_appointments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Appointment)
    if current_user.role == "patient":
        query = query.filter(Appointment.patient_id == current_user.id)
    elif current_user.role == "doctor":
        query = query.filter(Appointment.doctor_id == current_user.id)
    # admin: all appointments
    return query.order_by(Appointment.starts_at.desc()).all()


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    _check_appointment_access(appointment, current_user)
    return appointment


@router.patch("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    if current_user.role not in {"patient", "admin"}:
        raise HTTPException(status_code=403, detail="Only patients and admins can cancel appointments")
    if appointment.patient_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to cancel this appointment")
    if appointment.status != "scheduled":
        raise HTTPException(status_code=400, detail="Only scheduled appointments can be cancelled")

    appointment.status = "cancelled"
    db.commit()
    db.refresh(appointment)

    try:
        patient = db.query(User).filter(User.id == appointment.patient_id).first()
        doctor = db.query(User).filter(User.id == appointment.doctor_id).first()
        email_service.send_cancellation_notification(
            patient_email=patient.email,
            patient_name=patient.email,
            doctor_name=doctor.email,
            starts_at=appointment.starts_at.isoformat(),
        )
    except Exception:
        logger.exception(
            "Failed to send cancellation email",
            extra={"appointment_id": appointment.id},
        )

    return appointment


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule_appointment(
    appointment_id: int,
    payload: AppointmentReschedule,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    if current_user.role not in {"patient", "admin"}:
        raise HTTPException(status_code=403, detail="Only patients and admins can reschedule appointments")
    if appointment.patient_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to reschedule this appointment")
    if appointment.status != "scheduled":
        raise HTTPException(status_code=400, detail="Only scheduled appointments can be rescheduled")

    new_starts_at = _ensure_utc(payload.starts_at)
    new_ends_at = new_starts_at + timedelta(minutes=settings.APPOINTMENT_DURATION_MINUTES)
    now_utc = datetime.now(timezone.utc)
    if new_starts_at <= now_utc:
        raise HTTPException(status_code=400, detail="Appointment must be in the future")

    if not _slot_is_bookable(
        db,
        appointment.doctor_id,
        new_starts_at,
        new_ends_at,
        exclude_appointment_id=appointment.id,
    ):
        raise HTTPException(
            status_code=409, detail="This slot is no longer available"
        )

    appointment.starts_at = new_starts_at
    appointment.ends_at = new_ends_at
    try:
        db.commit()
        db.refresh(appointment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot is no longer available",
        )

    try:
        patient = db.query(User).filter(User.id == appointment.patient_id).first()
        doctor = db.query(User).filter(User.id == appointment.doctor_id).first()
        email_service.send_booking_confirmation(
            patient_email=patient.email,
            patient_name=patient.email,
            doctor_name=doctor.email,
            starts_at=new_starts_at.isoformat(),
            ends_at=new_ends_at.isoformat(),
        )
    except Exception:
        logger.exception(
            "Failed to send reschedule email",
            extra={"appointment_id": appointment.id},
        )

    return appointment
