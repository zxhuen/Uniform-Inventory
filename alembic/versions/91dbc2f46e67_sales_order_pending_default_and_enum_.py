"""sales order pending default and enum pending added

Revision ID: 91dbc2f46e67
Revises: 7f3a9c2d1e4b
Create Date: 2026-12-04 23:14:45.261257

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '91dbc2f46e67'
down_revision: Union[str, Sequence[str], None] = '7f3a9c2d1e4b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # PostgreSQL requires an enum value to be committed before it can be used
    # in a column default.
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE fulfillment_status "
            "ADD VALUE IF NOT EXISTS 'pending'"
        )

    op.alter_column(
        "sales_orders",
        "fulfillment_status",
        server_default=sa.text("'pending'"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "sales_orders",
        "fulfillment_status",
        server_default=None,
    )
    op.execute(
        "UPDATE sales_orders "
        "SET fulfillment_status = 'awaiting_stock' "
        "WHERE fulfillment_status = 'pending'"
    )
    op.execute(
        "CREATE TYPE fulfillment_status_old AS ENUM "
        "('awaiting_stock', 'partially_released', "
        "'ready_for_pickup', 'released')"
    )
    op.execute(
        "ALTER TABLE sales_orders "
        "ALTER COLUMN fulfillment_status TYPE fulfillment_status_old "
        "USING fulfillment_status::text::fulfillment_status_old"
    )
    op.execute("DROP TYPE fulfillment_status")
    op.execute(
        "ALTER TYPE fulfillment_status_old RENAME TO fulfillment_status"
    )
    op.alter_column(
        "sales_orders",
        "fulfillment_status",
        server_default=sa.text("'awaiting_stock'"),
    )
