from datetime import datetime, timezone
from pydantic import BaseModel, Field, ConfigDict, field_validator


def _ensure_utc(dt: datetime) -> datetime:
    """Convert naive datetime to UTC-aware datetime."""
    if dt is None:
        return dt
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AppointmentCreate(BaseModel):
    patient_id: int = Field(..., gt=0)
    doctor_id: int = Field(..., gt=0)
    start_datetime: datetime
    duration_minutes: int = Field(..., ge=15, le=180)

    @field_validator("start_datetime", mode="before")
    @classmethod
    def ensure_timezone(cls, v: datetime) -> datetime:
        """Ensure datetime is timezone-aware."""
        if isinstance(v, str):
            v = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return _ensure_utc(v)


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., gt=0)
    patient_id: int
    doctor_id: int
    start_datetime: datetime
    duration_minutes: int
    end_datetime: datetime
    created_at: datetime

    @field_validator("start_datetime", "end_datetime", "created_at", mode="before")
    @classmethod
    def ensure_timezone(cls, v: datetime) -> datetime:
        """Ensure datetime is timezone-aware."""
        return _ensure_utc(v)
