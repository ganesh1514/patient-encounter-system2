from datetime import datetime, timezone, timedelta, date, time
from sqlalchemy.orm import Session

from src.models.patient import Patient
from src.models.doctor import Doctor
from src.models.appointment import Appointment
from src.schemas.appointment import AppointmentCreate


class AppointmentConflictError(Exception):
    """Raised when appointment conflicts with existing appointment due to overlap."""

    pass


class AppointmentValidationError(Exception):
    """Raised when appointment validation fails."""

    pass


def _ensure_timezone_aware(dt: datetime) -> None:
    """Validate that datetime is timezone-aware."""
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise AppointmentValidationError("start_time must be timezone-aware")


def _normalize_datetime(dt: datetime) -> datetime:
    """
    Normalize datetime for comparison.
    If naive, assume UTC. If aware, convert to UTC.
    """
    if dt.tzinfo is None:
        # SQLite may return naive datetimes - assume UTC
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _check_overlap(
    existing_start_time: datetime,
    existing_duration: int,
    new_start_time: datetime,
    new_duration: int,
) -> bool:
    """
    Check if two appointments have an overlap.

    Two appointments overlap if:
    - new appointment starts before existing ends AND
    - new appointment ends after existing starts

    Args:
        existing_start_time: Start time of existing appointment
        existing_duration: Duration of existing appointment in minutes
        new_start_time: Start time of new appointment
        new_duration: Duration of new appointment in minutes

    Returns:
        True if there is an overlap, False otherwise
    """
    # Normalize both datetimes to handle SQLite's naive datetime issue
    existing_start_normalized = _normalize_datetime(existing_start_time)
    new_start_normalized = _normalize_datetime(new_start_time)

    # Calculate end times based on start_time and duration
    existing_end_time = existing_start_normalized + timedelta(minutes=existing_duration)
    new_end_time = new_start_normalized + timedelta(minutes=new_duration)

    # Check for overlap condition
    has_overlap = (
        new_start_normalized < existing_end_time
        and new_end_time > existing_start_normalized
    )
    return has_overlap


def _detect_scheduling_conflict(
    db: Session,
    doctor_id: int,
    start_time: datetime,
    duration: int,
) -> bool:
    """
    Detect if there is a scheduling conflict (overlap) for a doctor.

    Args:
        db: Database session
        doctor_id: The doctor's ID
        start_time: Proposed appointment start time
        duration: Proposed appointment duration in minutes

    Returns:
        True if overlap detected, False otherwise
    """
    existing_appointments = (
        db.query(Appointment).filter(Appointment.doctor_id == doctor_id).all()
    )

    for appointment in existing_appointments:
        existing_start_time = appointment.start_datetime
        existing_duration = appointment.duration_minutes

        if _check_overlap(existing_start_time, existing_duration, start_time, duration):
            return True  # Overlap found

    return False  # No overlap


def create_appointment(db: Session, payload: AppointmentCreate) -> Appointment:
    """
    Create a new appointment with validation and conflict checking.

    Validates:
    - start_time is timezone-aware
    - start_time is in the future
    - Patient exists
    - Doctor exists and is active
    - No overlap with existing appointments

    Raises:
        AppointmentValidationError: If validation fails
        AppointmentConflictError: If appointment has overlap with existing
    """
    # Extract start_time and duration from payload
    start_time = payload.start_datetime
    duration = payload.duration_minutes

    # Validate timezone-aware datetime
    _ensure_timezone_aware(start_time)

    # Validate appointment start_time is in the future
    if start_time <= datetime.now(timezone.utc):
        raise AppointmentValidationError(
            "Appointment start_time must be scheduled in the future"
        )

    # Validate duration is within bounds (15-180 minutes)
    if duration < 15 or duration > 180:
        raise AppointmentValidationError(
            f"Appointment duration must be between 15 and 180 minutes, got {duration}"
        )

    # Validate patient exists
    patient = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    if not patient:
        raise AppointmentValidationError("Patient not found")

    # Validate doctor exists
    doctor = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
    if not doctor:
        raise AppointmentValidationError("Doctor not found")

    # Validate doctor is active
    if not doctor.is_active:
        raise AppointmentValidationError(
            "Cannot schedule appointment: Doctor is inactive"
        )

    # Check for overlap with existing appointments
    has_overlap = _detect_scheduling_conflict(
        db=db,
        doctor_id=payload.doctor_id,
        start_time=start_time,
        duration=duration,
    )

    if has_overlap:
        raise AppointmentConflictError(
            f"Scheduling conflict: Doctor has an overlap with existing appointment "
            f"at start_time={start_time.isoformat()} with duration={duration} minutes"
        )

    # Create and persist appointment
    appointment = Appointment(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        start_datetime=start_time,
        duration_minutes=duration,
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


def get_appointments_by_date(
    db: Session, target_date: date, doctor_id: int | None = None
) -> list[Appointment]:
    """
    Retrieve appointments for a specific date, optionally filtered by doctor.

    Args:
        db: Database session
        target_date: The date to filter appointments
        doctor_id: Optional doctor ID to filter by

    Returns:
        List of appointments for the given date
    """
    # Create datetime range for the target date (UTC)
    start_of_day = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    end_of_day = datetime.combine(target_date, time.max, tzinfo=timezone.utc)

    query = db.query(Appointment).filter(
        Appointment.start_datetime >= start_of_day,
        Appointment.start_datetime <= end_of_day,
    )

    if doctor_id is not None:
        query = query.filter(Appointment.doctor_id == doctor_id)

    return query.order_by(Appointment.start_datetime).all()
