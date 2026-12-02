import asyncio
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.core.supbase_bucket import supabase
from app.models import User
from app.modules.login.login_repository import get_user_by_id
from app.modules.login.login_schema import LoginResponse
from sqlalchemy.exc import SQLAlchemyError



async def login_user(token: str, db: AsyncSession) -> User:
    try:
        auth_response = await asyncio.to_thread(
            supabase.auth.get_user,
            token,
        )
        auth_user = auth_response.user

        if auth_user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token.",
            )

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=401,
            detail="Authentication failed.",
        ) from exc


    try:
        async with db.begin():
            user = await get_user_by_id(db, auth_user.id)

            if user is None:
                user = User(
                    id=auth_user.id,
                    email=auth_user.email,
                    display_name=auth_user.user_metadata.get(
                        "full_name", ""
                    ),
                    avatar_url=auth_user.user_metadata.get(
                        "avatar_url"
                    ),
                )

                db.add(user)
                await db.flush()

        return user

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to process login.",
        ) from exc
