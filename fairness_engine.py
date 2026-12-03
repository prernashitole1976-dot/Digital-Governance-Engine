"""
fairness_engine.py — Smart Resource Allocation Algorithm
=========================================================

MATHEMATICAL MODEL
------------------
Fairness Score F(u, r, a) for user u requesting amount a from resource r:

  F = w1 * RolePriority(u.role)
    + w2 * ReputationScore(u)
    - w3 * UsageRatio(u, r)
    - w4 * DemandPressure(r)

Where:
  w1 = 0.30  (role weight)
  w2 = 0.35  (reputation weight — largest single factor)
  w3 = 0.20  (penalise heavy past users)
  w4 = 0.15  (penalise when resource under high demand)

  RolePriority  : admin=1.0, govt=0.85, researcher=0.65, citizen=0.50
  ReputationScore: directly from user.reputation_score (0.0–1.0)
  UsageRatio    : (user's approved amount for this resource) / per_user_limit
  DemandPressure: used_capacity / total_capacity

Allocation Decision:
  1. Reject if requested_amount > per_user_limit
  2. Reject if available_capacity < requested_amount
  3. Reject if F < FAIRNESS_THRESHOLD (0.30)
  4. Approve; allocated = min(requested_amount, available_capacity)

Reputation Update (after each decision):
  - Approved  : new_rep = old_rep + 0.02  (capped at 1.0)
  - Rejected  : no change
  - Admin flag: new_rep = old_rep * 0.80  (10% decay for flagged users)
"""

from typing import Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

import models

# ── Weights ──────────────────────────────────────────────────────────────────
W_ROLE       = 0.30
W_REPUTATION = 0.35
W_USAGE      = 0.20
W_DEMAND     = 0.15

FAIRNESS_THRESHOLD = 0.30   # minimum score to be approved

ROLE_PRIORITY = {
    models.UserRole.admin:              1.00,
    models.UserRole.government_official: 0.85,
    models.UserRole.researcher:          0.65,
    models.UserRole.citizen:             0.50,
}


def _usage_ratio(user_id: int, resource: models.Resource, db: Session) -> float:
    """How much of per_user_limit has this user already consumed for this resource."""
    total_approved = db.query(func.sum(models.ResourceRequest.allocated_amount)).filter(
        models.ResourceRequest.user_id    == user_id,
        models.ResourceRequest.resource_id == resource.id,
        models.ResourceRequest.status     == models.RequestStatus.approved,
    ).scalar() or 0.0
    if resource.per_user_limit == 0:
        return 1.0
    return min(1.0, total_approved / resource.per_user_limit)


def _demand_pressure(resource: models.Resource) -> float:
    """Fraction of total capacity already consumed."""
    if resource.total_capacity == 0:
        return 1.0
    return min(1.0, resource.used_capacity / resource.total_capacity)


def compute_fairness_score(
    user: models.User,
    resource: models.Resource,
    requested_amount: float,
    db: Session,
) -> float:
    """
    Compute F ∈ [0, 1].
    Higher = user has stronger claim to this allocation.
    """
    role_score   = ROLE_PRIORITY.get(user.role, 0.50)
    rep_score    = user.reputation_score                          # already 0–1
    usage_ratio  = _usage_ratio(user.id, resource, db)
    demand_press = _demand_pressure(resource)

    score = (
        W_ROLE       * role_score
      + W_REPUTATION * rep_score
      - W_USAGE      * usage_ratio
      - W_DEMAND     * demand_press
    )
    return round(max(0.0, min(1.0, score)), 4)


def allocate(
    user: models.User,
    resource: models.Resource,
    requested_amount: float,
    db: Session,
) -> Tuple[str, float, str, float]:
    """
    Run the full allocation decision.

    Returns:
        status          : "approved" | "rejected"
        allocated_amount: float
        reason          : human-readable explanation
        fairness_score  : float
    """
    # ── Guard 1: Flagged user ────────────────────────────────────────────────
    if user.is_flagged:
        return "rejected", 0.0, "Account flagged for suspicious activity.", 0.0

    # ── Guard 2: Resource inactive ───────────────────────────────────────────
    if not resource.is_active:
        return "rejected", 0.0, "Resource is currently inactive.", 0.0

    # ── Guard 3: Per-user limit ───────────────────────────────────────────────
    # Compute cumulative approved already
    already_approved = db.query(func.sum(models.ResourceRequest.allocated_amount)).filter(
        models.ResourceRequest.user_id    == user.id,
        models.ResourceRequest.resource_id == resource.id,
        models.ResourceRequest.status     == models.RequestStatus.approved,
    ).scalar() or 0.0

    if already_approved + requested_amount > resource.per_user_limit:
        remaining = max(0.0, resource.per_user_limit - already_approved)
        return (
            "rejected", 0.0,
            f"Per-user limit exceeded. You have {remaining:.2f} units remaining.",
            0.0,
        )

    # ── Guard 4: Capacity check ───────────────────────────────────────────────
    available = resource.available_capacity
    if available <= 0:
        return "rejected", 0.0, "Resource capacity exhausted.", 0.0

    # ── Fairness score ────────────────────────────────────────────────────────
    score = compute_fairness_score(user, resource, requested_amount, db)

    if score < FAIRNESS_THRESHOLD:
        return (
            "rejected", 0.0,
            f"Fairness score too low ({score:.2f}). "
            "Improve your reputation or reduce usage before requesting again.",
            score,
        )

    # ── Allocation (partial if needed) ────────────────────────────────────────
    allocated = min(requested_amount, available)
    reason = "Allocation approved."
    if allocated < requested_amount:
        reason = f"Partially approved. Only {allocated:.2f} units available."

    return "approved", allocated, reason, score


def update_reputation(user: models.User, approved: bool, db: Session) -> None:
    """
    Nudge reputation score after each resolved request.
    Approved  → +0.02 (max 1.0)
    Rejected  → no change (prevents gaming)
    """
    if approved:
        user.reputation_score = min(1.0, round(user.reputation_score + 0.02, 4))
        db.add(user)
        db.commit()


def apply_fraud_penalty(user: models.User, db: Session) -> None:
    """Called when admin flags a user for fraud."""
    user.reputation_score = round(user.reputation_score * 0.80, 4)
    user.is_flagged = True
    db.add(user)
    db.commit()
