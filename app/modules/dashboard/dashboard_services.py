from app.models import User
from app.modules.dashboard.dashboard_schema import DashboardProfileResponse


def load_dashboard(user: User) -> DashboardProfileResponse:
    return DashboardProfileResponse.model_validate(user)
