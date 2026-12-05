"""Move variant-level inventory to product-level inventory.

Revision ID: f4929c37ef8f
Revises: 91dbc2f46e67
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f4929c37ef8f"
down_revision: Union[str, Sequence[str], None] = "91dbc2f46e67"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    products_without_variants = bind.execute(
        sa.text(
            "SELECT p.id FROM products AS p "
            "LEFT JOIN product_variants AS v ON v.product_id = p.id "
            "WHERE v.id IS NULL LIMIT 1"
        )
    ).scalar_one_or_none()
    if products_without_variants is not None:
        raise RuntimeError(
            "Cannot migrate products without variants: "
            f"product id {products_without_variants} has no SKU or price to copy."
        )

    empty_student_strand = bind.execute(
        sa.text(
            "SELECT student_id FROM students "
            "WHERE strand IS NULL OR btrim(strand) = '' LIMIT 1"
        )
    ).scalar_one_or_none()
    if empty_student_strand is not None:
        raise RuntimeError(
            "Cannot map an empty student strand to a course: "
            f"student id {empty_student_strand}."
        )

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.execute(
        sa.text(
            "INSERT INTO courses (code, name) "
            "SELECT strand, strand FROM ("
            "  SELECT strand FROM students "
            "  UNION "
            "  SELECT strand FROM products WHERE strand IS NOT NULL"
            ") AS legacy_strands"
        )
    )

    op.add_column("products", sa.Column("course_id", sa.Integer(), nullable=True))
    op.add_column("products", sa.Column("sku", sa.String(100), nullable=True))
    op.add_column("products", sa.Column("gender", sa.String(20), nullable=True))
    op.add_column("products", sa.Column("size_id", sa.Integer(), nullable=True))
    op.add_column("products", sa.Column("color", sa.String(50), nullable=True))
    op.add_column(
        "products",
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=True),
    )

    op.execute(
        sa.text(
            "CREATE TEMPORARY TABLE _variant_product_map ("
            "  variant_id INTEGER PRIMARY KEY, "
            "  product_id INTEGER NOT NULL UNIQUE"
            ") ON COMMIT DROP"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO _variant_product_map (variant_id, product_id) "
            "SELECT id, product_id FROM ("
            "  SELECT id, product_id, "
            "         row_number() OVER (PARTITION BY product_id ORDER BY id) AS rn "
            "  FROM product_variants"
            ") AS ranked WHERE rn = 1"
        )
    )

    op.execute(
        sa.text(
            "WITH extra_variants AS MATERIALIZED ("
            "  SELECT v.id AS variant_id, "
            "         nextval(pg_get_serial_sequence('products', 'id')) AS new_id, "
            "         p.category_id, p.name, p.description, p.image_url, "
            "         p.is_active, p.created_at, p.updated_at, "
            "         c.id AS course_id, v.sku, v.gender, v.size_id, v.color, "
            "         v.unit_price "
            "  FROM ("
            "    SELECT id, product_id, sku, gender, size_id, color, unit_price, "
            "           row_number() OVER (PARTITION BY product_id ORDER BY id) AS rn "
            "    FROM product_variants"
            "  ) AS v "
            "  JOIN products AS p ON p.id = v.product_id "
            "  LEFT JOIN courses AS c ON c.name = p.strand "
            "  WHERE v.rn > 1"
            "), inserted_products AS ("
            "  INSERT INTO products ("
            "    id, category_id, course_id, sku, name, description, image_url, "
            "    gender, size_id, color, unit_price, is_active, created_at, updated_at"
            "  ) "
            "  SELECT new_id, category_id, course_id, sku, name, description, "
            "         image_url, gender, size_id, color, unit_price, is_active, "
            "         created_at, updated_at "
            "  FROM extra_variants RETURNING id"
            ") "
            "INSERT INTO _variant_product_map (variant_id, product_id) "
            "SELECT variant_id, new_id FROM extra_variants "
            "JOIN inserted_products ON inserted_products.id = new_id"
        )
    )
    op.execute(
        sa.text(
            "WITH first_variants AS ("
            "  SELECT v.id AS variant_id, v.product_id, v.sku, v.gender, "
            "         v.size_id, v.color, v.unit_price, p.strand, "
            "         row_number() OVER (PARTITION BY v.product_id ORDER BY v.id) AS rn "
            "  FROM product_variants AS v "
            "  JOIN products AS p ON p.id = v.product_id"
            ") "
            "UPDATE products AS p "
            "SET course_id = c.id, sku = v.sku, gender = v.gender, "
            "    size_id = v.size_id, color = v.color, unit_price = v.unit_price "
            "FROM first_variants AS v "
            "LEFT JOIN courses AS c ON c.name = v.strand "
            "WHERE p.id = v.product_id AND v.rn = 1"
        )
    )

    op.add_column("students", sa.Column("course_id", sa.Integer(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE students AS s SET course_id = c.id "
            "FROM courses AS c WHERE c.name = s.strand"
        )
    )
    op.alter_column("students", "course_id", nullable=False)
    op.create_foreign_key(
        "students_course_id_fkey", "students", "courses", ["course_id"], ["id"]
    )

    op.add_column(
        "inventory", sa.Column("product_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "inventory_movements", sa.Column("product_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "product_price_history",
        sa.Column("product_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "sales_order_items", sa.Column("product_id", sa.Integer(), nullable=True)
    )
    op.alter_column(
        "sales_order_items",
        "strand_snapshot",
        new_column_name="course_snapshot",
        type_=sa.String(150),
        existing_type=sa.String(50),
    )
    op.add_column(
        "sales_order_items", sa.Column("color_snapshot", sa.String(50), nullable=True)
    )
    op.add_column(
        "stock_order_items", sa.Column("product_id", sa.Integer(), nullable=True)
    )

    op.execute(
        sa.text(
            "UPDATE inventory AS t SET product_id = m.product_id "
            "FROM _variant_product_map AS m "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )
    op.execute(
        sa.text(
            "UPDATE inventory_movements AS t SET product_id = m.product_id "
            "FROM _variant_product_map AS m "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )
    op.execute(
        sa.text(
            "UPDATE product_price_history AS t SET product_id = m.product_id "
            "FROM _variant_product_map AS m "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )
    op.execute(
        sa.text(
            "UPDATE sales_order_items AS t SET product_id = m.product_id "
            "FROM _variant_product_map AS m "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )
    op.execute(
        sa.text(
            "UPDATE sales_order_items AS t SET color_snapshot = v.color "
            "FROM _variant_product_map AS m "
            "JOIN product_variants AS v ON v.id = m.variant_id "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )
    op.execute(
        sa.text(
            "UPDATE stock_order_items AS t SET product_id = m.product_id "
            "FROM _variant_product_map AS m "
            "WHERE t.product_variant_id = m.variant_id"
        )
    )

    op.drop_index(
        "ix_product_price_history_variant_effective_from",
        table_name="product_price_history",
    )
    op.drop_index(
        "ix_sales_order_items_order_variant", table_name="sales_order_items"
    )
    op.drop_index(
        "ix_stock_order_items_order_variant", table_name="stock_order_items"
    )

    op.drop_constraint(
        "inventory_product_variant_id_fkey", "inventory", type_="foreignkey"
    )
    op.drop_constraint(
        "inventory_product_variant_id_key", "inventory", type_="unique"
    )
    op.drop_constraint(
        "inventory_movements_product_variant_id_fkey",
        "inventory_movements",
        type_="foreignkey",
    )
    op.drop_constraint(
        "product_price_history_product_variant_id_fkey",
        "product_price_history",
        type_="foreignkey",
    )
    op.drop_constraint(
        "sales_order_items_product_variant_id_fkey",
        "sales_order_items",
        type_="foreignkey",
    )
    op.drop_constraint(
        "stock_order_items_product_variant_id_fkey",
        "stock_order_items",
        type_="foreignkey",
    )

    for table in (
        "inventory",
        "inventory_movements",
        "product_price_history",
        "sales_order_items",
        "stock_order_items",
    ):
        op.alter_column(table, "product_id", nullable=False)
        op.create_foreign_key(
            f"{table}_product_id_fkey", table, "products", ["product_id"], ["id"]
        )

    op.create_unique_constraint(
        "inventory_product_id_key", "inventory", ["product_id"]
    )
    op.create_index(
        "ix_product_price_history_product_effective_from",
        "product_price_history",
        ["product_id", "effective_from"],
    )
    op.create_index(
        "ix_sales_order_items_order_product",
        "sales_order_items",
        ["sales_order_id", "product_id"],
        unique=True,
    )
    op.create_index(
        "ix_stock_order_items_order_product",
        "stock_order_items",
        ["stock_order_id", "product_id"],
        unique=True,
    )
    op.create_foreign_key(
        "products_course_id_fkey", "products", "courses", ["course_id"], ["id"]
    )
    op.create_foreign_key(
        "products_size_id_fkey", "products", "sizes", ["size_id"], ["id"]
    )
    op.create_unique_constraint("products_sku_key", "products", ["sku"])
    op.alter_column("products", "sku", nullable=False)
    op.alter_column("products", "unit_price", nullable=False)

    for table in (
        "inventory",
        "inventory_movements",
        "product_price_history",
        "sales_order_items",
        "stock_order_items",
    ):
        op.drop_column(table, "product_variant_id")

    op.drop_column("students", "strand")
    op.drop_column("products", "strand")
    op.drop_table("product_variants")

    op.alter_column(
        "sales_orders", "fulfillment_status", server_default=None
    )
    op.execute(
        sa.text(
            "UPDATE sales_orders SET fulfillment_status = 'awaiting_stock' "
            "WHERE fulfillment_status = 'pending'"
        )
    )
    op.execute(
        sa.text(
            "CREATE TYPE fulfillment_status_new AS ENUM "
            "('awaiting_stock', 'partially_released', 'ready_for_pickup', 'released')"
        )
    )
    op.execute(
        sa.text(
            "ALTER TABLE sales_orders ALTER COLUMN fulfillment_status "
            "TYPE fulfillment_status_new USING fulfillment_status::text::fulfillment_status_new"
        )
    )
    op.execute(sa.text("DROP TYPE fulfillment_status"))
    op.execute(
        sa.text(
            "ALTER TYPE fulfillment_status_new RENAME TO fulfillment_status"
        )
    )
    op.alter_column(
        "sales_orders",
        "fulfillment_status",
        server_default=sa.text("'awaiting_stock'"),
    )


def downgrade() -> None:
    raise NotImplementedError(
        "This migration reshapes product and variant records and cannot be "
        "automatically reversed without a saved variant-to-product mapping."
    )
