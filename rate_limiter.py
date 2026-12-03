"""
rate_limiter.py — Simple in-memory rate limiter
Uses a sliding window counter per IP address.
For production, replace with Redis-backed slowapi.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from fastapi import Request, HTTPException


# window = 60 seconds, max 30 requests per window
RATE_LIMIT_WINDOW  = timedelta(seconds=60)
RATE_LIMIT_MAX     = 30

_request_log: dict[str, list[datetime]] = defaultdict(list)


def check_rate_limit(request: Request) -> None:
    """Call this as a FastAPI dependency: Depends(check_rate_limit)"""
    ip    = request.client.host
    now   = datetime.utcnow()
    cutoff = now - RATE_LIMIT_WINDOW

    # Prune old entries
    _request_log[ip] = [t for t in _request_log[ip] if t > cutoff]
    _request_log[ip].append(now)

    if len(_request_log[ip]) > RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {RATE_LIMIT_MAX} requests per minute.",
        )
