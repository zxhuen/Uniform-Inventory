from fastapi import APIRouter, Request, Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.limiter import limiter
from app.modules.login.login_services import login_user
from app.core.security import oauth2_scheme

router = APIRouter(prefix="/login", tags=["login"])


@router.post("/")
@limiter.limit("5/minute")
async def add_or_login_user(
    request: Request,
    access_token: HTTPAuthorizationCredentials | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
):
    return await login_user(access_token, db)