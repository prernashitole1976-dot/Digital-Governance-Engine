"""
Digital Governance Engine - FastAPI Backend
============================================
Main entry point. Registers all routers and middleware.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from database import engine, Base
from routers import auth, users, resources, requests_router, admin, analytics

# Create all tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Digital Governance Engine API",
    description="Fair, transparent, and secure allocation of public resources.",
    version="1.0.0",
)

# CORS — allow frontend and extension origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Tighten in production to specific domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router,             prefix="/api/auth",      tags=["Auth"])
app.include_router(users.router,            prefix="/api/users",     tags=["Users"])
app.include_router(resources.router,        prefix="/api/resources", tags=["Resources"])
app.include_router(requests_router.router,  prefix="/api/requests",  tags=["Requests"])
app.include_router(admin.router,            prefix="/api/admin",     tags=["Admin"])
app.include_router(analytics.router,        prefix="/api/analytics", tags=["Analytics"])


@app.get("/")
def root():
    return {"message": "Digital Governance Engine is running."}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": str(exc)})
