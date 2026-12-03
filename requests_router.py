"""routers/requests_router.py — Resource request lifecycle"""

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database import get_db
import models, schemas, security, fairness_engine, fraud_detection
from rate_limiter import check_rate_limit
from fastapi import Request

router = APIRouter()


@router.post("/", response_model=schemas.RequestOut)
def create_request(
    payload: schemas.RequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(security.get_current_user),
):
    # Rate limit check
    check_rate_limit(request)

    # Fraud check before processing
    fraud_result = fraud_detection.run_fraud_check(current_user, db)
    if fraud_result["flagged"]:
        raise HTTPException(403, f"Request blocked: {fraud_result['reason']}")

    # Validate resource exists
    resource = db.query(models.Resource).filter(models.Resource.id == payload.resource_id).first()
    if not resource:
        raise HTTPException(404, "Resource not found")

    # Run the fairness engine
    status, allocated, reason, score = fairness_engine.allocate(
        current_user, resource, payload.requested_amount, db
    )

    # Persist the request
    req = models.ResourceRequest(
        user_id          = current_user.id,
        resource_id      = resource.id,
        requested_amount = payload.requested_amount,
        allocated_amount = allocated,
        status           = models.RequestStatus.approved if status == "approved" else models.RequestStatus.rejected,
        fairness_score   = score,
        rejection_reason = reason if status == "rejected" else "",
        resolved_at      = datetime.utcnow(),
    )
    db.add(req)

    # Update resource usage if approved
    if status == "approved":
        resource.used_capacity += allocated
        db.add(resource)
        fairness_engine.update_reputation(current_user, approved=True, db=db)

    # Append audit log
    log = models.AuditLog(
        actor_id = current_user.id,
        action   = f"REQUEST_{status.upper()}",
        detail   = f"User {current_user.username} requested {payload.requested_amount} of '{resource.name}'. "
                   f"Allocated: {allocated}. Reason: {reason}",
    )
    db.add(log)
    db.commit()
    db.refresh(req)
    return req


@router.get("/", response_model=List[schemas.RequestOut])
def list_requests(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(security.get_current_user),
):
    """
    - Admin / Govt Official: see all requests
    - Others: see only their own
    """
    if current_user.role in (models.UserRole.admin, models.UserRole.government_official):
        return db.query(models.ResourceRequest).order_by(models.ResourceRequest.created_at.desc()).all()
    return (
        db.query(models.ResourceRequest)
        .filter(models.ResourceRequest.user_id == current_user.id)
        .order_by(models.ResourceRequest.created_at.desc())
        .all()
    )


@router.get("/{req_id}", response_model=schemas.RequestOut)
def get_request(
    req_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(security.get_current_user),
):
    req = db.query(models.ResourceRequest).filter(models.ResourceRequest.id == req_id).first()
    if not req:
        raise HTTPException(404, "Request not found")
    if req.user_id != current_user.id and current_user.role not in (
        models.UserRole.admin, models.UserRole.government_official
    ):
        raise HTTPException(403, "Access denied")
    return req
