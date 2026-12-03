# ⚖ Digital Governance Engine
### Fair, Transparent, and Secure Allocation of Public Resources

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                     CLIENT LAYER                        │
│                                                         │
│  ┌──────────────────┐        ┌───────────────────────┐  │
│  │  React Frontend  │        │  Chrome Extension     │  │
│  │  (index.html)    │        │  (Manifest V3)        │  │
│  │                  │        │                       │  │
│  │  • Dashboard     │        │  • Popup UI           │  │
│  │  • Resources     │        │  • Login / Stats      │  │
│  │  • Request Form  │        │  • Quick Requests     │  │
│  │  • Admin Panel   │        │  • Background Worker  │  │
│  └────────┬─────────┘        └──────────┬────────────┘  │
│           │  JWT Bearer Token            │               │
└───────────┼──────────────────────────────┼───────────────┘
            │         HTTPS REST           │
┌───────────▼──────────────────────────────▼───────────────┐
│                  FASTAPI BACKEND                          │
│                                                          │
│  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────┐  │
│  │  Auth   │ │Resources │ │ Requests │ │    Admin    │  │
│  │ Router  │ │  Router  │ │  Router  │ │   Router    │  │
│  └────┬────┘ └────┬─────┘ └────┬─────┘ └──────┬──────┘  │
│       └───────────┴────────────┴───────────────┘         │
│                        │                                  │
│            ┌───────────▼──────────────┐                  │
│            │     CORE MODULES         │                  │
│            │                          │                  │
│            │  • fairness_engine.py    │                  │
│            │  • fraud_detection.py    │                  │
│            │  • rate_limiter.py       │                  │
│            │  • security.py (JWT)     │                  │
│            └───────────┬──────────────┘                  │
│                        │                                  │
│            ┌───────────▼──────────────┐                  │
│            │  SQLAlchemy ORM Layer    │                  │
│            └───────────┬──────────────┘                  │
└────────────────────────┼─────────────────────────────────┘
                         │
             ┌───────────▼──────────────┐
             │  SQLite (dev)            │
             │  PostgreSQL (prod)       │
             └──────────────────────────┘
```

### Key Design Decisions

| Concern        | Solution                                                   |
|----------------|------------------------------------------------------------|
| Auth           | JWT (HS256), 8-hour expiry, role embedded in token         |
| Secrets        | `.env` / environment variables — never in code             |
| Fairness       | Weighted score: role + reputation − usage − demand         |
| Fraud          | Rule-based: burst detection + rejection pattern            |
| Rate Limiting  | Sliding window, in-memory (Redis for prod)                 |
| Audit Trail    | Every state-changing action logged to `audit_log`          |
| Scalability    | Swap `DATABASE_URL` env var to PostgreSQL — zero code change |

---

## 2. Fairness Engine — Mathematical Model

```
F(u, r, a) = 0.30 × RolePriority(u.role)
           + 0.35 × u.reputation_score
           − 0.20 × UsageRatio(u, r)
           − 0.15 × DemandPressure(r)

Where:
  RolePriority  : admin=1.0, govt=0.85, researcher=0.65, citizen=0.50
  UsageRatio    : user's approved allocation / per_user_limit   (0–1)
  DemandPressure: resource.used_capacity / resource.total_capacity (0–1)

Decision Rules (in order):
  1. REJECT if user is flagged
  2. REJECT if resource is inactive
  3. REJECT if already_approved + requested > per_user_limit
  4. REJECT if available_capacity ≤ 0
  5. REJECT if F < 0.30 (fairness threshold)
  6. APPROVE; allocated = min(requested, available_capacity)

Reputation Update:
  Approved → rep = min(1.0, rep + 0.02)
  Fraud flag → rep = rep × 0.80
```

---

## 3. Role-Based Access Control

| Endpoint                        | Citizen | Researcher | Govt Official | Admin |
|---------------------------------|:-------:|:----------:|:-------------:|:-----:|
| GET /api/resources              | ✅      | ✅         | ✅            | ✅    |
| POST /api/requests              | ✅      | ✅         | ✅            | ✅    |
| GET /api/requests (all)         | ❌      | ❌         | ✅            | ✅    |
| POST /api/resources             | ❌      | ❌         | ❌            | ✅    |
| GET /api/admin/users            | ❌      | ❌         | ❌            | ✅    |
| PATCH /api/admin/requests/*/override | ❌ | ❌         | ❌            | ✅    |
| GET /api/admin/audit-log        | ❌      | ❌         | ❌            | ✅    |

---

## 4. Project Structure

```
governance-engine/
│
├── backend/
│   ├── main.py                  # FastAPI app, CORS, router registration
│   ├── database.py              # SQLAlchemy engine + session
│   ├── models.py                # ORM table definitions
│   ├── schemas.py               # Pydantic request/response models
│   ├── security.py              # JWT, password hashing, role guards
│   ├── fairness_engine.py       # Core allocation algorithm
│   ├── fraud_detection.py       # Burst + rejection pattern detection
│   ├── rate_limiter.py          # Sliding window rate limiter
│   ├── requirements.txt
│   ├── .env.example
│   └── routers/
│       ├── __init__.py
│       ├── auth.py              # Register / Login
│       ├── users.py             # Profile + history
│       ├── resources.py         # CRUD resources
│       ├── requests_router.py   # Submit + view requests
│       ├── admin.py             # Admin override + audit log
│       └── analytics.py        # Dashboard stats + charts
│
├── frontend/
│   └── index.html               # Complete React SPA (single file)
│
├── extension/
│   ├── manifest.json            # Manifest V3
│   ├── popup.html               # Extension popup UI
│   ├── popup.js                 # All popup logic
│   ├── background.js            # Service worker
│   └── icons/                   # Add icon16.png, icon48.png, icon128.png
│
└── database/
    └── schema.sql               # Raw SQL schema (backup / reference)
```

---

## 5. Backend Setup & Run

```bash
# 1. Clone / enter backend directory
cd governance-engine/backend

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your .env file
cp .env.example .env
# Edit .env — set a strong SECRET_KEY

# 5. Run the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# API docs will be available at:
#   http://localhost:8000/docs   (Swagger UI)
#   http://localhost:8000/redoc  (ReDoc)
```

**Environment Variables:**

| Variable       | Required | Description                      |
|----------------|----------|----------------------------------|
| `SECRET_KEY`   | Yes      | JWT signing secret (min 32 chars)|
| `DATABASE_URL` | No       | Defaults to SQLite               |

---

## 6. Frontend Setup & Run

```bash
cd governance-engine/frontend

# Option A: Serve directly (Python)
python -m http.server 3000
# Open http://localhost:3000

# Option B: Any static server
npx serve .

# IMPORTANT: Edit BASE_URL in index.html (line ~148) to point to your backend:
# const BASE_URL = "http://localhost:8000";   # local dev
# const BASE_URL = "https://your-api.render.com";  # production
```

---

## 7. Chrome Extension Setup

```
1. Open Chrome → chrome://extensions/
2. Enable "Developer mode" (top right toggle)
3. Click "Load unpacked"
4. Select the governance-engine/extension/ folder
5. The extension icon appears in the toolbar

IMPORTANT before loading:
  - Add icon images to extension/icons/
    (icon16.png, icon48.png, icon128.png — any ⚖ or governance icon)
  - Edit BASE_URL in popup.js and background.js to match your backend
```

---

## 8. Integration Guide

### Frontend → Backend
```
1. User logs in → POST /api/auth/login → receives JWT token
2. Token stored in localStorage ("dge_token")
3. Every subsequent API call sends:  Authorization: Bearer <token>
4. Backend validates JWT, extracts user_id and role from payload
5. Role-based guards enforce access control per route
```

### Extension → Backend
```
1. User logs in via popup → token saved in chrome.storage.local (secure)
2. popup.js reads token from storage → calls backend APIs directly
3. background.js service worker handles periodic health checks via alarms
4. CORS on backend allows extension origin (host_permissions in manifest)
```

### Backend → Database
```
1. SQLAlchemy creates all tables on startup (Base.metadata.create_all)
2. Dependency injection: every route receives a DB session via Depends(get_db)
3. Transactions auto-committed; sessions closed in finally block
4. Switch to PostgreSQL: just change DATABASE_URL env var — no code changes
```

---

## 9. Deployment Guide

### Backend → Render.com (Free Tier)

```bash
# 1. Push backend/ to a GitHub repo

# 2. On Render:
#    New → Web Service → Connect repo
#    Build Command:  pip install -r requirements.txt
#    Start Command:  uvicorn main:app --host 0.0.0.0 --port $PORT
#    Add environment variables:
#       SECRET_KEY = <strong random string>
#       DATABASE_URL = <postgresql connection string from Render Postgres>
```

### Frontend → Vercel / Netlify

```bash
# Vercel (simplest):
npx vercel --prod

# Netlify drag-and-drop:
# Just drag the frontend/ folder into netlify.com/drop

# After deploy, update BASE_URL in index.html to your Render backend URL
# then redeploy the frontend.
```

### PostgreSQL (Render / Supabase)

```bash
# Render: Add a PostgreSQL database → copy the "Internal Connection URL"
# Supabase: Project settings → Database → Connection string (URI)

# Set as DATABASE_URL in backend environment variables
# SQLAlchemy handles the rest automatically
```

---

## 10. API Reference

| Method | Endpoint                              | Auth       | Description               |
|--------|---------------------------------------|------------|---------------------------|
| POST   | /api/auth/register                    | None       | Create account            |
| POST   | /api/auth/login                       | None       | Get JWT token             |
| GET    | /api/users/me                         | Any user   | Own profile               |
| GET    | /api/users/me/requests                | Any user   | Own request history       |
| GET    | /api/resources                        | Any user   | List active resources     |
| POST   | /api/resources                        | Admin      | Create resource           |
| PATCH  | /api/resources/{id}                   | Admin      | Update resource           |
| POST   | /api/requests                         | Any user   | Submit allocation request |
| GET    | /api/requests                         | Admin/Govt | All requests              |
| GET    | /api/analytics/summary                | Any user   | System-wide stats         |
| GET    | /api/analytics/resources-usage        | Any user   | Capacity utilisation      |
| GET    | /api/analytics/requests-over-time     | Any user   | Daily request counts      |
| GET    | /api/admin/users                      | Admin      | All users                 |
| PATCH  | /api/admin/users/{id}                 | Admin      | Update user (flag/role)   |
| PATCH  | /api/admin/requests/{id}/override     | Admin      | Override decision         |
| GET    | /api/admin/audit-log                  | Admin      | Full audit trail          |

---

## 11. Future Enhancements

| Feature                | Description                                               |
|------------------------|-----------------------------------------------------------|
| Redis Rate Limiting    | Replace in-memory limiter with Redis + slowapi            |
| ML Fraud Detection     | Train logistic regression on historical request patterns  |
| Geo-based Allocation   | Restrict resources to user's region / jurisdiction        |
| Email Notifications    | SendGrid integration for approval/rejection emails        |
| OAuth2 / SSO           | Google / Gov ID login support                             |
| WebSocket Updates      | Live dashboard updates without polling                    |
| API Gateway            | Kong / AWS API Gateway for advanced rate limiting + auth  |
| Multi-tenant           | Namespace resources by department / organisation          |
| Export Reports         | CSV / PDF export of usage analytics                       |
| Mobile App             | React Native extension of the same API                    |
