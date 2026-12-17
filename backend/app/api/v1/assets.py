from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_active_user
from app.core.config import settings
from app.db.session import get_db
from app.models.asset import HardwareAsset
from app.models.employee import Employee
from app.models.user import User
from app.schemas.asset import AssetAccessEmployee, AssetAccessUpdate, HardwareAssetFields, HardwareAssetOut
from app.services.auth_service import lock_user


def require_asset_admin(user: User = Depends(get_active_user)) -> None:
    if not user.is_super_admin:
        raise HTTPException(status_code=403, detail="Only Super Admins can manage hardware assets.")


def require_asset_viewer(user: User = Depends(get_active_user)) -> None:
    if not user.can_view_assets:
        raise HTTPException(status_code=403, detail="Your account does not have Assets view access.")


def require_asset_editor(user: User = Depends(get_active_user)) -> None:
    if not user.can_edit_assets:
        raise HTTPException(status_code=403, detail="Your account does not have Assets edit access.")


router = APIRouter(prefix="/assets", tags=["Assets"])
Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[HardwareAssetOut], dependencies=[Depends(require_asset_viewer)])
def list_assets(db: Database, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return db.scalars(select(HardwareAsset).order_by(HardwareAsset.id.desc())).all()


@router.get("/access", response_model=list[AssetAccessEmployee], dependencies=[Depends(require_asset_admin)])
def list_asset_access(db: Database, response: Response):
    response.headers["Cache-Control"] = "no-store"
    query = (
        select(
            Employee.id.label("employee_id"), Employee.employee_code, Employee.name,
            User.email, User.is_active, User.asset_view_access.label("can_view_assets"),
            User.asset_edit_access.label("can_edit_assets"),
        )
        .join(User, User.id == Employee.user_id)
        .where(func.lower(User.email).not_in(settings.super_admin_email_set))
        .order_by(func.lower(Employee.name), Employee.id)
    )
    return db.execute(query).mappings().all()


@router.put("/access/{employee_id}", response_model=AssetAccessEmployee, dependencies=[Depends(require_asset_admin)])
def set_asset_access(employee_id: int, payload: AssetAccessUpdate, db: Database):
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    user = employee.user
    lock_user(db, user)
    if user.is_super_admin:
        raise HTTPException(status_code=409, detail="Super Admins already have full Assets access.")
    if payload.can_view_assets and not user.is_active:
        raise HTTPException(status_code=409, detail="Choose an active employee to grant Assets access.")
    user.asset_view_access = payload.can_view_assets
    user.asset_edit_access = payload.can_edit_assets
    db.commit()
    return AssetAccessEmployee(
        employee_id=employee.id, employee_code=employee.employee_code, name=employee.name,
        email=user.email, is_active=user.is_active, can_view_assets=user.asset_view_access,
        can_edit_assets=user.asset_edit_access,
    )


@router.post("", response_model=HardwareAssetOut, status_code=201, dependencies=[Depends(require_asset_editor)])
def create_asset(payload: HardwareAssetFields, db: Database):
    asset = HardwareAsset(**payload.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.delete("/{asset_id}", status_code=204, dependencies=[Depends(require_asset_admin)])
def delete_asset(asset_id: int, db: Database):
    asset = db.get(HardwareAsset, asset_id, with_for_update=True)
    if asset is None:
        raise HTTPException(status_code=404, detail="Hardware asset not found.")
    db.delete(asset)
    db.commit()


@router.put("/{asset_id}", response_model=HardwareAssetOut, dependencies=[Depends(require_asset_editor)])
def update_asset(asset_id: int, payload: HardwareAssetFields, db: Database):
    asset = db.get(HardwareAsset, asset_id, with_for_update=True)
    if asset is None:
        raise HTTPException(status_code=404, detail="Hardware asset not found.")
    values = payload.model_dump()
    if "assigned_to" not in payload.model_fields_set:
        values.pop("assigned_to")
    for field, value in values.items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    return asset
