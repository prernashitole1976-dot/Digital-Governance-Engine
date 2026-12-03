"""routers/analytics.py — Usage analytics for dashboard charts"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
import models, schemas, security

router = APIRouter()


@router.get("/summary", response_model=schemas.AnalyticsSummary)
def analytics_summary(
    db: Session = Depends(get_db),
    _: models.User = Depends(security.get_current_user),
):
    total_users     = db.query(func.count(models.User.id)).scalar()
    total_resources = db.query(func.count(models.Resource.id)).scalar()
    total_requests  = db.query(func.count(models.ResourceRequest.id)).scalar()
    approved        = db.query(func.count(models.ResourceRequest.id)).filter(
        models.ResourceRequest.status == models.RequestStatus.approved).scalar()
    rejected        = db.query(func.count(models.ResourceRequest.id)).filter(
        models.ResourceRequest.status == models.RequestStatus.rejected).scalar()
    avg_score       = db.query(func.avg(models.ResourceRequest.fairness_score)).scalar() or 0.0
    flagged_users   = db.query(func.count(models.User.id)).filter(
        models.User.is_flagged == True).scalar()

    return schemas.AnalyticsSummary(
        total_users       = total_users,
        total_resources   = total_resources,
        total_requests    = total_requests,
        approved_requests = approved,
        rejected_requests = rejected,
        avg_fairness_score= round(avg_score, 3),
        flagged_users     = flagged_users,
    )


@router.get("/resources-usage")
def resources_usage(
    db: Session = Depends(get_db),
    _: models.User = Depends(security.get_current_user),
):
    """Returns capacity utilisation per resource — used for bar chart."""
    resources = db.query(models.Resource).all()
    return [
        {
            "name":             r.name,
            "total_capacity":   r.total_capacity,
            "used_capacity":    r.used_capacity,
            "utilisation_pct":  round((r.used_capacity / r.total_capacity * 100) if r.total_capacity else 0, 1),
        }
        for r in resources
    ]


@router.get("/requests-over-time")
def requests_over_time(
    db: Session = Depends(get_db),
    _: models.User = Depends(security.get_current_user),
):
    """Daily request count for the past 30 days."""
    rows = (
        db.query(
            func.date(models.ResourceRequest.created_at).label("day"),
            func.count(models.ResourceRequest.id).label("count"),
        )
        .group_by("day")
        .order_by("day")
        .limit(30)
        .all()
    )
    return [{"day": str(r.day), "count": r.count} for r in rows]
