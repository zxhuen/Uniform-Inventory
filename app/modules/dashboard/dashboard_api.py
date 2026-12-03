from fastapi import APIRouter, Depends

from app.models import User
from app.modules.auth.auth_services import get_current_user
from app.modules.dashboard.dashboard_schema import DashboardProfileResponse
from app.modules.dashboard.dashboard_services import load_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/load-dashboard", response_model=DashboardProfileResponse)
async def dashboard_load(
    current_user: User = Depends(get_current_user),
) -> DashboardProfileResponse:
    return load_dashboard(current_user)
