from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category


async def get_categories_from_repository(db: AsyncSession) -> list[Category]:
    result = await db.execute(select(Category).where(Category.is_active.is_(True)))
    return list(result.scalars().all())
