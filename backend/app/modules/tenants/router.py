from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.tenants.schemas import TenantOnboardRequest, TenantOnboardResponse
from app.modules.tenants.service import TenantOnboardError, onboard_tenant

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post("/onboard", response_model=TenantOnboardResponse, status_code=status.HTTP_201_CREATED)
async def onboard(payload: TenantOnboardRequest, db: AsyncSession = Depends(get_db)) -> TenantOnboardResponse:
    try:
        result = await onboard_tenant(db, payload)
    except TenantOnboardError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return TenantOnboardResponse(
        tenant=result["tenant"],
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
    )
