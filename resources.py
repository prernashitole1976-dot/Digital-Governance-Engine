"""routers/resources.py — CRUD for resources (admin creates, everyone reads)"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database import get_db
import models, schemas, security

router = APIRouter()


@router.get("/", response_model=List[schemas.ResourceOut])
def list_resources(db: Session = Depends(get_db)):
    return db.query(models.Resource).filter(models.Resource.is_active == True).all()


@router.get("/{resource_id}", response_model=schemas.ResourceOut)
def get_resource(resource_id: int, db: Session = Depends(get_db)):
    r = db.query(models.Resource).filter(models.Resource.id == resource_id).first()
    if not r:
        raise HTTPException(404, "Resource not found")
    return r


@router.post("/", response_model=schemas.ResourceOut)
def create_resource(
    payload: schemas.ResourceCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(security.require_admin),
):
    if db.query(models.Resource).filter(models.Resource.name == payload.name).first():
        raise HTTPException(400, "Resource name already exists")
    r = models.Resource(**payload.dict())
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


@router.patch("/{resource_id}", response_model=schemas.ResourceOut)
def update_resource(
    resource_id: int,
    payload: schemas.ResourceUpdate,
    db: Session = Depends(get_db),
    _: models.User = Depends(security.require_admin),
):
    r = db.query(models.Resource).filter(models.Resource.id == resource_id).first()
    if not r:
        raise HTTPException(404, "Resource not found")
    for field, value in payload.dict(exclude_none=True).items():
        setattr(r, field, value)
    db.commit()
    db.refresh(r)
    return r


@router.delete("/{resource_id}")
def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(security.require_admin),
):
    r = db.query(models.Resource).filter(models.Resource.id == resource_id).first()
    if not r:
        raise HTTPException(404, "Resource not found")
    r.is_active = False
    db.commit()
    return {"message": "Resource deactivated"}
