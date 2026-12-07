"""Add active flag to sizes.

Revision ID: a6c820d1f349
Revises: 919b3227ba44
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6c820d1f349"
down_revision: Union[str, Sequence[str], None] = "919b3227ba44"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sizes",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("sizes", "is_active")
