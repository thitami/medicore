from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Enum
import enum
from app.database import Base


class AppointmentStatus(str, enum.Enum):
    pending   = "pending"
    confirmed = "confirmed"
    cancelled = "cancelled"
    completed = "completed"


class Appointment(Base):
    __tablename__ = "appointments"

    id              = Column(String, primary_key=True)
    patient_id      = Column(String, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    practitioner_id = Column(String, ForeignKey("practitioners.id", ondelete="CASCADE"), nullable=False)
    starts_at       = Column(DateTime(timezone=True), nullable=False)
    ends_at         = Column(DateTime(timezone=True), nullable=False)
    status          = Column(Enum(AppointmentStatus), default=AppointmentStatus.pending, nullable=False)
    reason          = Column(Text)
    notes           = Column(Text)
    created_at      = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at      = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                             onupdate=lambda: datetime.now(timezone.utc))