import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, Depends
from app.models import User, UserUsage
from app.core.security import oauth2_scheme
from app.core.database import get_db
from fastapi.security import HTTPAuthorizationCredentials
from app.core.supbase_bucket import supabase

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Missing authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        response = await asyncio.to_thread(supabase.auth.get_user, token)
        auth_user = response.user

        if auth_user is None:
            raise HTTPException(status_code=401, detail="Invalid token.")

        result = await db.execute(
            select(User)
            .where(User.id == auth_user.id)
            .options(
                joinedload(User.subscription),
                joinedload(User.usage),
            )
        )
        user = result.scalars().first()

        if user is None:
            raise HTTPException(status_code=401, detail="User not found.")

        return user

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token.",
        )

