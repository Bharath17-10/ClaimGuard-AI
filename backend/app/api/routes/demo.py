from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.services.provider_comparison import (
    ProviderComparison,
    ProviderKeyStatusResponse,
    check_provider_keys,
    compare_synthetic_scenario,
    get_provider_key_status,
)

router = APIRouter(
    prefix="/demo",
    tags=["synthetic-demo"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/provider-status", response_model=ProviderKeyStatusResponse)
def provider_status() -> ProviderKeyStatusResponse:
    return get_provider_key_status()


@router.post("/provider-status/check", response_model=ProviderKeyStatusResponse)
async def check_provider_status() -> ProviderKeyStatusResponse:
    return await check_provider_keys()


@router.post("/provider-comparison", response_model=ProviderComparison)
async def compare_providers() -> ProviderComparison:
    return await compare_synthetic_scenario()
