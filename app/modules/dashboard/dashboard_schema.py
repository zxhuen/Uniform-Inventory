from pydantic import BaseModel, ConfigDict


class DashboardProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    display_name: str
    avatar_url: str | None
