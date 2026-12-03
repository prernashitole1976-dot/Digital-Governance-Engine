"""
fraud_detection.py — Rule-based fraud detection
================================================
Checks for suspicious patterns and flags users automatically.
Can be extended to an ML model (logistic regression / isolation forest).

Rules:
  1. Burst requests: >10 requests in 10 minutes  → flag
  2. Repeated rejected requests: >5 rejections in 24h → flag
  3. Requesting >90% of per_user_limit in one shot → suspicious (warn, don't flag)
"""

from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func

import models
import fairness_engine


# Tunable thresholds
BURST_REQUEST_COUNT  = 10
BURST_WINDOW_MINUTES = 10
REJECT_COUNT_LIMIT   = 5
REJECT_WINDOW_HOURS  = 24


def check_burst(user_id: int, db: Session) -> bool:
    """True if user made too many requests in a short window."""
    cutoff = datetime.utcnow() - timedelta(minutes=BURST_WINDOW_MINUTES)
    count = db.query(func.count(models.ResourceRequest.id)).filter(
        models.ResourceRequest.user_id  == user_id,
        models.ResourceRequest.created_at >= cutoff,
    ).scalar() or 0
    return count >= BURST_REQUEST_COUNT


def check_repeated_rejections(user_id: int, db: Session) -> bool:
    """True if user has been rejected many times recently."""
    cutoff = datetime.utcnow() - timedelta(hours=REJECT_WINDOW_HOURS)
    count = db.query(func.count(models.ResourceRequest.id)).filter(
        models.ResourceRequest.user_id  == user_id,
        models.ResourceRequest.status   == models.RequestStatus.rejected,
        models.ResourceRequest.created_at >= cutoff,
    ).scalar() or 0
    return count >= REJECT_COUNT_LIMIT


def run_fraud_check(user: models.User, db: Session) -> dict:
    """
    Run all fraud checks for a user.
    Returns {"flagged": bool, "reason": str}
    """
    if check_burst(user.id, db):
        fairness_engine.apply_fraud_penalty(user, db)
        return {"flagged": True, "reason": "Burst request pattern detected."}

    if check_repeated_rejections(user.id, db):
        fairness_engine.apply_fraud_penalty(user, db)
        return {"flagged": True, "reason": "Repeated rejection pattern detected."}

    return {"flagged": False, "reason": ""}
