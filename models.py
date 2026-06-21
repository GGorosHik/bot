from sqlalchemy import Column, Integer, String, DateTime, Enum, BigInteger
from datetime import datetime
import enum
from database import Base

class StatusEnum(enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    username = Column(String, nullable=True)
    role = Column(String, nullable=False)
    status = Column(Enum(StatusEnum), default=StatusEnum.pending)
    reject_reason = Column(String, nullable=True)
    message_id_in_admin_chat = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)