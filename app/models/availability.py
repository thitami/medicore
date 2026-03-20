from sqlalchemy import Column, String, Integer, Time, Boolean, ForeignKey
from app.database import Base


class AvailabilityRule(Base):
    __tablename__ = "availability_rules"

    id                     = Column(String, primary_key=True)
    practitioner_id        = Column(String, ForeignKey("practitioners.id", ondelete="CASCADE"), nullable=False)
    day_of_week            = Column(Integer, nullable=False)  # 0=Monday, 6=Sunday
    start_time             = Column(Time, nullable=False)
    end_time               = Column(Time, nullable=False)
    slot_duration_minutes  = Column(Integer, nullable=False, default=30)
    is_active              = Column(Boolean, default=True)