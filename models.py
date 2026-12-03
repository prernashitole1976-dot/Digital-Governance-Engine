"""
models.py — ORM table definitions
Tables: users, resources, resource_requests, audit_log
"""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, ForeignKey, Text, Enum as SAEnum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from database import Base


class UserRole(str, enum.Enum):
    citizen            = "citizen"
    researcher         = "researcher"
    government_official = "government_official"
    admin              = "admin"


class RequestStatus(str, enum.Enum):
    pending  = "pending"
    approved = "approved"
    rejected = "rejected"
    overridden = "overridden"


# ─── User ───────────────────────────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    username        = Column(String(80),  unique=True, nullable=False, index=True)
    email           = Column(String(120), unique=True, nullable=False, index=True)
    hashed_password = Column(String(256), nullable=False)
    role            = Column(SAEnum(UserRole), default=UserRole.citizen)

    # Reputation: 0.0 – 1.0 (starts at 0.5, updated by engine)
    reputation_score = Column(Float, default=0.5)
    is_active        = Column(Boolean, default=True)
    is_flagged       = Column(Boolean, default=False)   # fraud flag
    created_at       = Column(DateTime(timezone=True), server_default=func.now())

    requests = relationship("ResourceRequest", back_populates="user")


# ─── Resource ────────────────────────────────────────────────────────────────
class Resource(Base):
    __tablename__ = "resources"

    id              = Column(Integer, primary_key=True, index=True)
    name            = Column(String(120), unique=True, nullable=False)
    description     = Column(Text, default="")
    total_capacity  = Column(Float, nullable=False)      # e.g. GB, compute units, slots
    used_capacity   = Column(Float, default=0.0)
    per_user_limit  = Column(Float, nullable=False)      # max single user can request
    priority_level  = Column(Integer, default=1)         # 1 = low … 5 = critical
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())

    requests = relationship("ResourceRequest", back_populates="resource")

    @property
    def available_capacity(self):
        return max(0.0, self.total_capacity - self.used_capacity)


# ─── Resource Request ────────────────────────────────────────────────────────
class ResourceRequest(Base):
    __tablename__ = "resource_requests"

    id              = Column(Integer, primary_key=True, index=True)
    user_id         = Column(Integer, ForeignKey("users.id"), nullable=False)
    resource_id     = Column(Integer, ForeignKey("resources.id"), nullable=False)
    requested_amount = Column(Float, nullable=False)
    allocated_amount = Column(Float, default=0.0)
    status          = Column(SAEnum(RequestStatus), default=RequestStatus.pending)

    # Fairness engine outputs
    fairness_score  = Column(Float, default=0.0)   # computed allocation score
    rejection_reason = Column(Text, default="")
    admin_note      = Column(Text, default="")

    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at     = Column(DateTime(timezone=True), nullable=True)

    user     = relationship("User",     back_populates="requests")
    resource = relationship("Resource", back_populates="requests")


# ─── Audit Log ───────────────────────────────────────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_log"

    id         = Column(Integer, primary_key=True, index=True)
    actor_id   = Column(Integer, ForeignKey("users.id"), nullable=True)
    action     = Column(String(120), nullable=False)
    detail     = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
