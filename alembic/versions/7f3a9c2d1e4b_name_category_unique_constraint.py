"""Name the category name unique constraint.

Revision ID: 7f3a9c2d1e4b
Revises: 1004db698321
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op


revision: str = "7f3a9c2d1e4b"
down_revision: Union[str, Sequence[str], None] = "1004db698321"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE categories RENAME CONSTRAINT categories_name_key "
        "TO uq_categories_name"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE categories RENAME CONSTRAINT uq_categories_name "
        "TO categories_name_key"
    )
