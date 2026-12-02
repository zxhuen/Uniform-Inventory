from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    display_name: str
    avatar_url: str | None