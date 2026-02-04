from datetime import datetime, timezone, timedelta
from sqlalchemy import ForeignKey, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Appointment(Base):
    __tablename__ = "appointments"  # Changed from "ganesh_b_appointments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id"), nullable=False, index=True  # Changed
    )
    doctor_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("doctors.id"), nullable=False, index=True  # Changed
    )
    start_datetime: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, index=True  # Changed from TIMESTAMP
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,  # Changed from TIMESTAMP
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    @property
    def end_datetime(self) -> datetime:
        """Calculate appointment end time (not stored in database)."""
        return self.start_datetime + timedelta(minutes=self.duration_minutes)
