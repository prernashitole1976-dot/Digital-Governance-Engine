"""routers/admin.py — Admin panel: user management, request overrides, audit log"""

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database import get_db
import models, schemas, security, fairness_engine

router = APIRouter()


# ─── Users ───────────────────────────────────────────────────────────────────
@router.get("/users", response_model=List[schemas.UserOut])
def list_all_users(
    db: Session = Depends(get_db),
    _: models.User = Depends(security.require_admin),
):
    return db.query(models.User).all()


@router.patch("/users/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    db: Session = Depends(get_db),
    admin: models.User = Depends(security.require_admin),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")

    was_flagged = user.is_flagged
    for field, value in payload.dict(exclude_none=True).items():
        setattr(user, field, value)

    # Apply fraud penalty if admin is flagging this user
    if payload.is_flagged and not was_flagged:
        fairness_engine.apply_fraud_penalty(user, db)

    db.add(user)
    log = models.AuditLog(
        actor_id=admin.id,
        action="ADMIN_UPDATE_USER",
        detail=f"Admin updated user {user_id}: {payload.dict(exclude_none=True)}",
    )
    db.add(log)
    db.commit()
    db.refresh(user)
    return user


# ─── Request Override ────────────────────────────────────────────────────────
@router.patch("/requests/{req_id}/override", response_model=schemas.RequestOut)
def override_request(
    req_id: int,
    payload: schemas.AdminOverride,
    db: Session = Depends(get_db),
    admin: models.User = Depends(security.require_admin),
):
    req = db.query(models.ResourceRequest).filter(models.ResourceRequest.id == req_id).first()
    if not req:
        raise HTTPException(404, "Request not found")

    old_status = req.status
    req.status      = models.RequestStatus.overridden
    req.admin_note  = payload.admin_note
    req.resolved_at = datetime.utcnow()

    if payload.allocated_amount is not None:
        # Adjust resource usage delta
        delta = payload.allocated_amount - req.allocated_amount
        resource = db.query(models.Resource).filter(models.Resource.id == req.resource_id).first()
        if resource:
            resource.used_capacity = max(0.0, resource.used_capacity + delta)
            db.add(resource)
        req.allocated_amount = payload.allocated_amount

    log = models.AuditLog(
        actor_id=admin.id,
        action="ADMIN_OVERRIDE",
        detail=f"Admin overrode request {req_id}. Old status: {old_status}. Note: {payload.admin_note}",
    )
    db.add(log)
    db.commit()
    db.refresh(req)
    return req


# ─── Audit Log ───────────────────────────────────────────────────────────────
@router.get("/audit-log")
def get_audit_log(
    db: Session = Depends(get_db),
    _: models.User = Depends(security.require_admin),
    limit: int = 100,
):
    logs = (
        db.query(models.AuditLog)
        .order_by(models.AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id":         l.id,
            "actor_id":   l.actor_id,
            "action":     l.action,
            "detail":     l.detail,
            "created_at": l.created_at,
        }
        for l in logs
    ]
