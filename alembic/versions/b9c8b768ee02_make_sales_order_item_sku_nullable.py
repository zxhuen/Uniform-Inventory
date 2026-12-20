"""make sales order item sku nullable

Revision ID: b9c8b768ee02
Revises: 8d4e2c6a9b71
Create Date: 2026-12-20 21:14:14.734258

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b9c8b768ee02"
down_revision: Union[str, Sequence[str], None] = "8d4e2c6a9b71"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Allow sales order items to store a null SKU snapshot."""
    op.alter_column(
        "sales_order_items",
        "sku_snapshot",
        existing_type=sa.String(length=100),
        nullable=True,
    )


def downgrade() -> None:
    """Restore the non-null SKU snapshot column."""
    op.execute(
        "UPDATE sales_order_items "
        "SET sku_snapshot = 'PRD-' || CAST(product_id AS VARCHAR) "
        "WHERE sku_snapshot IS NULL"
    )
    op.alter_column(
        "sales_order_items",
        "sku_snapshot",
        existing_type=sa.String(length=100),
        nullable=False,
    )
