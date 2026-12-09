"""Add active flag to stock orders.

Revision ID: 7c1d9a4e2f60
Revises: 3a7f2c91d604
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7c1d9a4e2f60"
down_revision: Union[str, Sequence[str], None] = "3a7f2c91d604"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "stock_orders",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("stock_orders", "is_active")
