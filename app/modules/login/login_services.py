import asyncio
import logging

from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.core.supbase_bucket import supabase
from app.models import User
from app.modules.login.login_repository import get_user_by_id
from sqlalchemy.exc import SQLAlchemyError


logger = logging.getLogger(__name__)


async def login_user(token: HTTPAuthorizationCredentials, db: AsyncSession) -> User:
    try:
        auth_response = await asyncio.to_thread(
            supabase.auth.get_user,
            token.credentials,
        )
        auth_user = auth_response.user

        if auth_user is None:
            logger.warning("Login rejected: authentication provider returned no user")
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token.",
            )

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Login authentication provider request failed")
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
                created_user = True
            else:
                created_user = False

        if created_user:
            logger.info("Login succeeded; created local user")
        else:
            logger.info("Login succeeded; found existing local user")
        return user

    except SQLAlchemyError as exc:
        logger.exception("Login failed while reading or writing user data")
        raise HTTPException(
            status_code=500,
            detail="Unable to process login.",
        ) from exc
