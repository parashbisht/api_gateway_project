from datetime import datetime, time, timedelta, date
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.models.availability import DoctorAvailability
from app.models.blocked_period import BlockedPeriod
from app.models.appointment import Appointment
from app.schemas.availability import (
    AvailabilityCreate,
    AvailabilityOut,
    BlockedPeriodCreate,
    BlockedPeriodOut,
    SlotOut,
)
from app.deps import get_current_user, require_doctor_or_admin
from app.core.config import settings

router = APIRouter(prefix="/api/v1/doctors", tags=["availability"])


def _get_active_doctor_user(db: Session, doctor_id: int) -> User:
    user = (
        db.query(User)
        .filter(User.id == doctor_id, User.role == "doctor", User.is_active == True)  # noqa: E712
        .first()
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return user


@router.post(
    "/{doctor_id}/availability",
    response_model=AvailabilityOut,
    status_code=status.HTTP_201_CREATED,
)
def add_availability(
    doctor_id: int,
    payload: AvailabilityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_doctor_or_admin),
):
    _get_active_doctor_user(db, doctor_id)

    is_owner = current_user.id == doctor_id
    if current_user.role != "admin" and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only set availability for yourself",
        )

    availability = DoctorAvailability(
        doctor_id=doctor_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    db.add(availability)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Working hours already set for this weekday",
        )
    db.refresh(availability)
    return AvailabilityOut.model_validate(availability)


@router.post(
    "/{doctor_id}/blocked-periods",
    response_model=BlockedPeriodOut,
    status_code=status.HTTP_201_CREATED,
)
def add_blocked_period(
    doctor_id: int,
    payload: BlockedPeriodCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_doctor_or_admin),
):
    _get_active_doctor_user(db, doctor_id)

    is_owner = current_user.id == doctor_id
    if current_user.role != "admin" and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only block periods for yourself",
        )

    blocked = BlockedPeriod(
        doctor_id=doctor_id,
        starts_at=payload.starts_at.astimezone(ZoneInfo("UTC")),
        ends_at=payload.ends_at.astimezone(ZoneInfo("UTC")),
        reason=payload.reason,
    )
    db.add(blocked)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Blocked period conflicts with existing data",
        )
    db.refresh(blocked)
    return BlockedPeriodOut.model_validate(blocked)


@router.get("/{doctor_id}/slots", response_model=list[SlotOut])
def get_available_slots(
    doctor_id: int,
    requested_date: date = Query(..., alias="date", description="Date in YYYY-MM-DD format"),
    db: Session = Depends(get_db),
):
    _get_active_doctor_user(db, doctor_id)

    tz = ZoneInfo(settings.CLINIC_TIMEZONE)
    if requested_date < datetime.now(tz).date():
        return []
    weekday = requested_date.weekday()

    availability = (
        db.query(DoctorAvailability)
        .filter(
            DoctorAvailability.doctor_id == doctor_id,
            DoctorAvailability.day_of_week == weekday,
        )
        .first()
    )
    if availability is None:
        return []

    day_start_local = datetime.combine(requested_date, availability.start_time).replace(tzinfo=tz)
    day_end_local = datetime.combine(requested_date, availability.end_time).replace(tzinfo=tz)
    utc = ZoneInfo("UTC")
    day_start_utc = day_start_local.astimezone(utc)
    day_end_utc = day_end_local.astimezone(utc)

    blocked = (
        db.query(BlockedPeriod)
        .filter(
            BlockedPeriod.doctor_id == doctor_id,
            BlockedPeriod.starts_at < day_end_utc,
            BlockedPeriod.ends_at > day_start_utc,
        )
        .all()
    )
    booked = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.status == "scheduled",
            Appointment.starts_at < day_end_utc,
            Appointment.ends_at > day_start_utc,
        )
        .all()
    )

    duration = timedelta(minutes=settings.APPOINTMENT_DURATION_MINUTES)
    slots: list[SlotOut] = []
    current = day_start_local
    while current + duration <= day_end_local:
        slot_start_utc = current.astimezone(utc)
        slot_end_utc = (current + duration).astimezone(utc)

        is_blocked = any(
            b.starts_at < slot_end_utc and b.ends_at > slot_start_utc for b in blocked
        )
        is_booked = any(
            a.starts_at < slot_end_utc and a.ends_at > slot_start_utc for a in booked
        )

        if not is_blocked and not is_booked:
            slots.append(SlotOut(starts_at=slot_start_utc, ends_at=slot_end_utc))

        current += duration

    return slots
