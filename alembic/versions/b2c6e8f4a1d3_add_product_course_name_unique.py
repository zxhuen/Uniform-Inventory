"""Add unique course/name constraint to products.

Revision ID: b2c6e8f4a1d3
Revises: a6c820d1f349
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c6e8f4a1d3"
down_revision: Union[str, Sequence[str], None] = "a6c820d1f349"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_products_course_id_name",
        "products",
        ["course_id", "name"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_products_course_id_name",
        "products",
        type_="unique",
    )
