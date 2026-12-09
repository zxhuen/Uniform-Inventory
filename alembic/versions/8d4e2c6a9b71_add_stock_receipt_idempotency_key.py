"""Add idempotency key to stock receipts.

Revision ID: 8d4e2c6a9b71
Revises: 7c1d9a4e2f60
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8d4e2c6a9b71"
down_revision: Union[str, Sequence[str], None] = "7c1d9a4e2f60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("stock_receipts") as batch_op:
        batch_op.add_column(
            sa.Column("idempotency_key", sa.String(length=100), nullable=True)
        )
        batch_op.create_unique_constraint(
            "uq_stock_receipts_idempotency_key",
            ["idempotency_key"],
        )


def downgrade() -> None:
    with op.batch_alter_table("stock_receipts") as batch_op:
        batch_op.drop_constraint(
            "uq_stock_receipts_idempotency_key",
            type_="unique",
        )
        batch_op.drop_column("idempotency_key")
