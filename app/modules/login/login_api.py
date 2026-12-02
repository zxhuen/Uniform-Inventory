from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import async_get_db
from app.core.limiter import limiter
from app.modules.login.login_services import login_user
from app.core.security import oauth2_scheme

router = APIRouter(prefix="/login", tags=["login"])


@router.post("/")
@limiter.limit("5/minute")
async def add_person(
    request: Request,
    access_token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(async_get_db),
):
    return await login_user(access_token, db)