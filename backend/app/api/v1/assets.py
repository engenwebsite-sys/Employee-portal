from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_active_user
from app.db.session import get_db
from app.models.asset import HardwareAsset
from app.models.user import User
from app.schemas.asset import HardwareAssetFields, HardwareAssetOut


def require_asset_admin(user: User = Depends(get_active_user)) -> None:
    if not user.is_super_admin:
        raise HTTPException(status_code=403, detail="Only Super Admins can manage hardware assets.")


router = APIRouter(prefix="/assets", tags=["Assets"], dependencies=[Depends(require_asset_admin)])
Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[HardwareAssetOut])
def list_assets(db: Database, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return db.scalars(select(HardwareAsset).order_by(HardwareAsset.id.desc())).all()


@router.post("", response_model=HardwareAssetOut, status_code=201)
def create_asset(payload: HardwareAssetFields, db: Database):
    asset = HardwareAsset(**payload.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.put("/{asset_id}", response_model=HardwareAssetOut)
def update_asset(asset_id: int, payload: HardwareAssetFields, db: Database):
    asset = db.get(HardwareAsset, asset_id, with_for_update=True)
    if asset is None:
        raise HTTPException(status_code=404, detail="Hardware asset not found.")
    for field, value in payload.model_dump().items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    return asset
