from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Text
from app.database import Base


class Practitioner(Base):
    __tablename__ = "practitioners"

    id         = Column(String, primary_key=True)
    first_name = Column(String(100), nullable=False)
    last_name  = Column(String(100), nullable=False)
    specialty  = Column(String(200), nullable=False)
    email      = Column(String(255), nullable=False, unique=True)
    phone      = Column(String(50))
    address    = Column(Text, nullable=False)
    latitude   = Column(Float)
    longitude  = Column(Float)
    bio        = Column(Text)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))