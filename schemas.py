"""
schemas.py — Pydantic request/response models (separate from ORM models)
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from models import UserRole, RequestStatus


# ─── Auth ────────────────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: Optional[UserRole] = UserRole.citizen

class LoginRequest(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: int


# ─── User ────────────────────────────────────────────────────────────────────
class UserOut(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole
    reputation_score: float
    is_active: bool
    is_flagged: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    is_flagged: Optional[bool] = None


# ─── Resource ────────────────────────────────────────────────────────────────
class ResourceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = ""
    total_capacity: float = Field(..., gt=0)
    per_user_limit: float = Field(..., gt=0)
    priority_level: int = Field(default=1, ge=1, le=5)

class ResourceOut(BaseModel):
    id: int
    name: str
    description: str
    total_capacity: float
    used_capacity: float
    per_user_limit: float
    priority_level: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class ResourceUpdate(BaseModel):
    total_capacity: Optional[float] = None
    per_user_limit: Optional[float] = None
    priority_level: Optional[int] = None
    is_active: Optional[bool] = None


# ─── Request ─────────────────────────────────────────────────────────────────
class RequestCreate(BaseModel):
    resource_id: int
    requested_amount: float = Field(..., gt=0)

class RequestOut(BaseModel):
    id: int
    user_id: int
    resource_id: int
    requested_amount: float
    allocated_amount: float
    status: RequestStatus
    fairness_score: float
    rejection_reason: str
    admin_note: str
    created_at: datetime
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True

class AdminOverride(BaseModel):
    status: RequestStatus
    allocated_amount: Optional[float] = None
    admin_note: str = ""


# ─── Analytics ───────────────────────────────────────────────────────────────
class AnalyticsSummary(BaseModel):
    total_users: int
    total_resources: int
    total_requests: int
    approved_requests: int
    rejected_requests: int
    avg_fairness_score: float
    flagged_users: int
