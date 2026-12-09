# School Sales, Procurement, and Inventory System

## Database Tables and Business Workflows

> **Purpose:** This document explains the purpose of each table, how the
> records relate to one another, and how the main business workflows
> move through the system.
>
> **Scope:** This is a design document based on the workflow decisions
> discussed so far. It is not a substitute for the final DBML schema or
> confirmation of the accounting office's business rules. Column names
> and data types should be reconciled with the final schema before
> implementation.

------------------------------------------------------------------------

## 1. System overview

The application is not only an inventory tracker. It coordinates several
connected business processes:

1.  Product catalog management
2.  Student records
3.  Sales orders and payments
4.  Order fulfillment and product releases
5.  Stock requests to the main branch
6.  Physical stock receiving
7.  Inventory balances and movement history
8.  Operational reporting and audit history

The central design principle is to preserve the difference between
**what was requested or purchased** and **what physically happened**.

Examples:

-   A student order records what the student purchased. A release
    records what the student actually received.
-   A stock order records what the school requested from the main
    branch. A stock receipt records what physically arrived.
-   The inventory table stores the current balance. Inventory movements
    explain why that balance changed.

This separation makes partial fulfillment, partial deliveries,
corrections, and historical reporting possible.

### High-level relationship

``` text
users ───────────────┐
                     ├── sales_orders ── sales_order_items
students ────────────┘         │                   │
                               ├── sales_payments  │
                               │                   │
                               └── sales_releases ─┴── sales_release_items
                                                               │
                                                               │
categories ── products ── product_variants ── inventory        │
                                  │              │              │
                                  │              └──────────────┤
                                  │                             │
                                  ├── stock_order_items         │
                                  │          │                  │
                                  │      stock_orders           │
                                  │          │                  │
                                  │      stock_receipts         │
                                  │          │                  │
                                  └── stock_receipt_items ──────┘
                                               │
                                        inventory_movements
```

The diagram is conceptual. The final foreign keys should be defined
explicitly in the schema.

------------------------------------------------------------------------

## 2. Core entities and tables

## 2.1 `users`

**Purpose:** Stores the application's staff or user accounts.

Existing table:

  Column           Purpose
  ---------------- ------------------------
  `id`             UUID primary key
  `email`          User email
  `display_name`   Display name
  `avatar_url`     Optional profile image
  `created_at`     Creation timestamp
  `updated_at`     Last update timestamp

Other tables can reference `users.id` to identify who performed an
operation.

Examples:

-   `sales_orders.created_by`
-   `sales_payments.received_by`
-   `sales_releases.released_by`
-   `stock_orders.created_by`

Do not create a second staff/users table if this existing table already
serves that purpose.

## 2.2 `students`

**Purpose:** Stores the students who can make purchases.

Existing table:

  Column             Purpose
  ------------------ -------------------------
  `student_id`       Integer primary key
  `last_name`        Student last name
  `first_name`       Student first name
  `middle_initial`   Optional middle initial
  `strand`           Student's strand
  `created_at`       Creation timestamp
  `updated_at`       Last update timestamp

A sales order references the student who made the purchase.

The student's current strand can help staff identify the appropriate
products, but historical sales items should preserve enough product
information to remain understandable if catalog information changes
later.

## 2.3 `categories`

**Purpose:** Groups products into broad types.

Examples:

-   Uniforms
-   Books
-   Accessories

A category is not the same as a strand. A strand identifies which
academic program a product belongs to; a category identifies what kind
of product it is.

## 2.4 `products`

**Purpose:** Represents the catalog-level product.

Examples:

-   BMMA Polo
-   BMMA Pants
-   BSIT Polo
-   BSIT Pants
-   General school notebook

Suggested conceptual fields:

  Field                        Purpose
  ---------------------------- ----------------------------------------------------------
  `id`                         Product primary key
  `category_id`                Product category
  `name`                       Product name
  `strand`                     Optional strand association for strand-specific products
  `description`                Optional product description
  `is_active`                  Whether the product is available for new transactions
  `created_at`, `updated_at`   Timestamps

Each strand-specific uniform piece is its own product. For example, BMMA
Polo and BSIT Polo are separate products, not one generic Polo product
with strand treated as a size variant.

For products that do not belong to a strand, `strand` can be null.

## 2.5 `product_variants`

**Purpose:** Represents a separately identifiable and stockable version
of a product.

Examples:

-   BMMA Polo / Male / Small
-   BMMA Polo / Male / Medium
-   BMMA Polo / Female / Medium

Suggested conceptual fields:

  Field                        Purpose
  ---------------------------- -----------------------------------------------------
  `id`                         Variant primary key
  `product_id`                 Parent product
  `sku`                        Unique stock-keeping identifier
  `gender`                     Optional attribute
  `size_id` or `size`          Optional size
  `is_active`                  Whether the variant can be used in new transactions
  `created_at`, `updated_at`   Timestamps

A variant is the unit that inventory tracks. If Male Medium and Female
Medium are stocked separately, they need separate variants.

Avoid building a generic attribute engine unless the actual product
requirements justify it.

## 2.6 `inventory`

**Purpose:** Stores the current inventory balance for each product
variant.

Suggested conceptual fields:

  -----------------------------------------------------------------------
  Field                               Purpose
  ----------------------------------- -----------------------------------
  `id`                                Inventory record primary key

  `product_variant_id`                Variant being tracked; normally
                                      unique

  `on_hand_quantity`                  Physical quantity currently held

  `reserved_quantity`                 Quantity committed to orders but
                                      not yet handed over

  `reorder_level`                     Optional threshold for
                                      replenishment

  `updated_at`                        Last balance update
  -----------------------------------------------------------------------

Important calculations:

``` text
available_quantity = on_hand_quantity - reserved_quantity
```

Definitions:

-   **On hand:** Physical stock at the school, including reserved items.
-   **Reserved:** Stock committed to orders but still physically
    present.
-   **Available:** Stock that is not already committed.

A reservation does not mean stock physically entered or left the
building. Therefore, reserving stock does not create an inventory
movement.

Useful constraints:

``` text
on_hand_quantity >= 0
reserved_quantity >= 0
reserved_quantity <= on_hand_quantity
```

## 2.7 `sales_orders`

**Purpose:** Represents a student's purchase transaction.

A sales order is the header for the entire purchase. It identifies the
student, the staff member who created it, and the order-level
information.

Suggested conceptual fields:

  Field                        Purpose
  ---------------------------- ------------------------------------
  `id`                         Sales order UUID
  `reference_number`           Human-readable unique order number
  `student_id`                 Student who made the purchase
  `created_by`                 Staff user who created the order
  `payment_status`             Payment state
  `fulfillment_status`         Fulfillment state
  `total_amount`               Order total
  `created_at`, `updated_at`   Timestamps

Payment and fulfillment are separate concepts.

For example, an order can be fully paid while some products are still
unavailable. Do not use payment status to represent whether products
have been handed over.

## 2.8 `sales_order_items`

**Purpose:** Stores the individual products and quantities purchased in
a sales order.

Example: a student purchases 10 BMMA Polo uniforms and 5 BMMA Pants. The
order has two item rows.

Suggested conceptual fields:

  Field                     Purpose
  ------------------------- --------------------------------
  `id`                      Order item primary key
  `sales_order_id`          Parent sales order
  `product_variant_id`      Purchased variant
  `product_name_snapshot`   Product name at purchase time
  `sku_snapshot`            SKU at purchase time
  `size_snapshot`           Optional size at purchase time
  `unit_price`              Price at purchase time
  `quantity`                Quantity purchased
  `amount`                  Line total
  `created_at`              Creation timestamp

**Why preserve snapshots?**

The order should remain understandable even if the product name, SKU,
size label, or current catalog price changes later. The unit price
snapshot is especially important: historical orders must not silently
change when the current product price changes.

The original ordered quantity must remain unchanged. Do not overwrite it
with the remaining quantity.

## 2.9 `sales_payments`

**Purpose:** Records money collected for a sales order.

Suggested conceptual fields:

  Field                 Purpose
  --------------------- ------------------------------------
  `id`                  Payment primary key
  `sales_order_id`      Related sales order
  `amount`              Amount collected
  `payment_method`      Cash or another accepted method
  `payment_reference`   Optional external/reference number
  `received_by`         Staff user who accepted payment
  `paid_at`             Time payment was received
  `created_at`          Creation timestamp

Keeping payments as separate records provides a transaction history and
allows multiple payment entries if the business later permits partial
payments.

The exact payment-status rules must match the accounting office's
policy. If partial payments are allowed, a `partially_paid` state may be
needed. Refund handling should also be explicitly designed rather than
simply deleting or overwriting the original payment.

## 2.10 `sales_releases`

**Purpose:** Records each occasion on which products are handed over to
a student.

A sales order can have multiple release records.

Suggested conceptual fields:

  Field              Purpose
  ------------------ --------------------------------------
  `id`               Release UUID
  `sales_order_id`   Sales order being fulfilled
  `released_by`      Staff user who performed the release
  `released_at`      Actual release time
  `notes`            Optional notes
  `created_at`       Creation timestamp

Do **not** make `sales_order_id` unique if partial releases are allowed.
One order may be fulfilled through several release events.

## 2.11 `sales_release_items`

**Purpose:** Records exactly which order items and quantities were
handed over during each release event.

Suggested conceptual fields:

  Field                   Purpose
  ----------------------- -------------------------------
  `id`                    Release item primary key
  `sales_release_id`      Parent release
  `sales_order_item_id`   Original purchased order item
  `quantity_released`     Quantity handed over
  `created_at`            Creation timestamp

This table is necessary for partial releases.

Example:

A student purchases 10 uniforms.

  Release                Quantity released
  -------------------- -------------------
  Release 1                              6
  Release 2                              2
  **Total released**                 **8**

Remaining quantity:

``` text
remaining_quantity = ordered_quantity - total_released_quantity
remaining_quantity = 10 - 8
remaining_quantity = 2
```

The original order item continues to say that 10 were purchased. Release
item rows provide the history of what was handed over.

The backend must prevent the cumulative released quantity from exceeding
the ordered quantity.

## 2.12 `stock_orders`

**Purpose:** Represents a stock request/order sent to the main branch.

This is the request document, not proof that the requested stock has
arrived.

Suggested fields:

  Field                Purpose
  -------------------- ------------------------------
  `id`                 Stock order UUID
  `reference_number`   Autogenerated unique UUID stock order reference
  `created_by`         User who created the request
  `status`             Receiving progress
  `ordered_at`         When the request was created
  `updated_at`         Last update timestamp

A stock order can contain many requested product variants.

## 2.13 `stock_order_items`

**Purpose:** Stores each product variant and quantity requested in a
stock order.

Suggested fields:

  Field                  Purpose
  ---------------------- ------------------------------------
  `id`                   Stock order item primary key
  `stock_order_id`       Parent stock order
  `product_variant_id`   Requested variant
  `ordered_quantity`     Original requested quantity
  `unit_cost`            Optional procurement cost snapshot
  `created_at`           Creation timestamp

A useful uniqueness rule is one row per variant per stock order:

``` text
UNIQUE(stock_order_id, product_variant_id)
```

The original `ordered_quantity` must not be reduced when deliveries
arrive. It records what was requested.

## 2.14 `stock_receipts`

**Purpose:** Records an actual delivery received from the main branch.

A stock order can have multiple receipts because the main branch may
deliver the requested products in separate batches.

Suggested conceptual fields:

  Field              Purpose
  ------------------ --------------------------------------
  `id`               Receipt UUID
  `stock_order_id`   Stock order being fulfilled
  `received_by`      Staff user who accepted the delivery
  `received_at`      Actual receiving time
  `notes`            Optional delivery notes
  `created_at`       Creation timestamp

## 2.15 `stock_receipt_items`

**Purpose:** Records the actual quantity received for a specific stock
order item during a particular delivery.

Suggested fields:

  Field                   Purpose
  ----------------------- -------------------------------
  `id`                    Receipt item primary key
  `stock_receipt_id`      Parent receipt
  `stock_order_item_id`   Original requested stock item
  `received_quantity`     Quantity physically received
  `created_at`            Creation timestamp

The relationship to `stock_order_item_id` lets the system compare actual
deliveries with the original request.

Example:

A stock order requests:

  Product          Ordered quantity
  -------------- ------------------
  BMMA uniform                   20
  BSIT uniform                   20

The main branch initially delivers only 10 BSIT uniforms.

First receipt:

  Product          Received quantity
  -------------- -------------------
  BSIT uniform                    10

The stock order is now partially received. The remaining quantities are
calculated from the original request:

  Product          Ordered   Received so far   Remaining
  -------------- --------- ----------------- -----------
  BMMA uniform          20                 0          20
  BSIT uniform          20                10          10

A later receipt can record the remaining delivery. Do not replace the
original ordered quantities with received quantities.

## 2.16 `inventory_movements`

**Purpose:** Provides an audit trail of physical inventory changes.

The `inventory` table answers:

> How much stock do we currently have?

The `inventory_movements` table answers:

> Why did the stock quantity change?

Suggested conceptual fields:

  Field                     Purpose
  ------------------------- -------------------------------------
  `id`                      Movement primary key
  `product_variant_id`      Variant whose stock changed
  `movement_type`           `stock_in`, `sale`, or `adjustment`
  `quantity`                Signed quantity change
  `stock_receipt_item_id`   Optional source receipt item
  `sales_release_item_id`   Optional source release item
  `notes`                   Optional explanation
  `created_by`              User responsible, if applicable
  `created_at`              Movement timestamp

Examples:

  Event                     Movement type     Quantity
  ------------------------- --------------- ----------
  Receive 20 uniforms       `stock_in`             +20
  Release 6 uniforms        `sale`                  -6
  Record 2 missing units    `adjustment`            -2
  Find 3 additional units   `adjustment`            +3

A movement should reference the event that caused the physical change.
For sales, that is the release item---not merely the original sales
order item---because one order item can be released in multiple batches.

Do not create inventory movements for reservations. Reservations change
the reserved balance, not the physical on-hand quantity.

------------------------------------------------------------------------

## 3. Main business workflows

## 3.1 Product setup

1.  Staff creates or selects a category.
2.  Staff creates a product, such as `BMMA Polo`.
3.  Staff creates the stockable variants, such as Male Small, Male
    Medium, and Female Medium.
4.  Each variant receives a unique SKU.
5.  An inventory record is created for each tracked variant, initially
    with zero stock or the appropriate opening balance.

**Important:** Products and variants already referenced by historical
transactions should generally be deactivated rather than deleted.

## 3.2 Creating a student sales order

1.  Staff searches for and selects a student.
2.  Staff selects the products and variants.
3.  Staff enters quantities.
4.  Backend validates that the variants are active and quantities are
    valid.
5.  Backend reads the applicable current prices.
6.  Backend creates the `sales_orders` header.
7.  Backend creates the corresponding `sales_order_items`.
8.  Backend stores price and other necessary snapshots.
9.  Backend calculates the order total.
10. Backend applies the agreed reservation policy.

The reservation policy is a business decision that must be confirmed.
For example, the school may reserve stock when an order is created, or
only after payment. Do not silently assume one policy.

Creating an order is not the same as handing products over. It should
not create a sale inventory movement.

## 3.3 Recording payment

1.  Staff opens the sales order.
2.  Backend checks the order and applicable payment rules.
3.  Staff records the amount and payment method.
4.  Backend inserts a `sales_payments` record.
5.  Backend updates or derives the order's payment status.
6.  Backend commits the transaction.

Payment and fulfillment remain separate. A paid order may still be
waiting for stock or awaiting pickup.

## 3.4 Checking fulfillment availability

For each sales order item:

``` text
remaining_to_release =
    ordered_quantity - total_quantity_already_released
```

The backend compares the remaining quantity with the available or
reserved inventory, according to the school's reservation policy.

Possible outcomes:

-   No required quantity is available: the order remains awaiting stock.
-   Some quantities have already been handed over: the order is
    partially released.
-   All remaining quantities are available and ready for handover: the
    order is ready for pickup.
-   All ordered quantities have been handed over: the order is released.

The exact state-transition rules should be implemented consistently in
one service/domain workflow rather than duplicated across API endpoints.

## 3.5 Releasing products to a student

A release is a physical handover event.

Example:

-   Student ordered 10 uniforms.
-   Six are available and reserved.
-   Staff hands over six uniforms.

The backend should perform the following as one database transaction:

1.  Lock or safely update the relevant order and inventory records.
2.  Calculate the remaining quantity for each order item.
3.  Validate that the requested release quantities are positive.
4.  Validate that the cumulative released quantity will not exceed the
    ordered quantity.
5.  Validate that sufficient stock is available/reserved under the
    chosen policy.
6.  Create a `sales_releases` record.
7.  Create one or more `sales_release_items`.
8.  Decrease `on_hand_quantity` by the physically released quantity.
9.  Decrease `reserved_quantity` by the quantity released, if that
    quantity had been reserved.
10. Insert corresponding `inventory_movements` rows with negative
    quantities.
11. Recalculate/update the order fulfillment status.
12. Commit.

If a critical step fails, roll back the whole transaction. Do not leave
a release record without the corresponding inventory changes, or
inventory changes without the release history.

### Partial release example

A student orders 10 uniforms.

  Event                Quantity
  ------------------ ----------
  Original order             10
  First release               6
  Second release              2
  Still to release            2

The sales order remains partially released until the final two uniforms
are handed over. Only then does the order become fully released.

## 3.6 Creating a stock order for the main branch

1.  Staff identifies the variants that need replenishment.
2.  Staff creates a `stock_orders` header.
3.  Staff adds `stock_order_items` with the requested quantities.
4.  The system stores the original requested quantities.
5.  The stock order begins in the ordered state.

A stock order does not increase inventory. It represents a request, not
a delivery.

## 3.7 Receiving stock from the main branch

Example:

A stock order requests 20 BMMA uniforms and 20 BSIT uniforms. The main
branch sends 10 BSIT uniforms first.

The backend should:

1.  Lock or safely validate the stock order and relevant stock order
    items.
2.  Calculate the remaining receivable quantity for each item.
3.  Validate that the receipt quantities are positive.
4.  Validate that the cumulative received quantity will not exceed the
    ordered quantity.
5.  Create a `stock_receipts` record.
6.  Create `stock_receipt_items` for the actual quantities received.
7.  Increase the corresponding inventory `on_hand_quantity`.
8.  Insert positive `stock_in` inventory movements linked to the receipt
    items.
9.  Recalculate the stock order status.
10. Commit.

The first delivery increases only the BSIT inventory by 10. It does not
change the original requested quantities.

A later receipt records the next delivery and increases inventory again.

### Stock order status calculation

For each stock order item:

``` text
remaining_to_receive =
    ordered_quantity - total_received_quantity
```

At the stock order level:

-   `ordered`: nothing has been received yet.
-   `partially_received`: some quantity has been received, but at least
    one quantity remains outstanding.
-   `received`: all non-cancelled requested quantities have been
    received.

Cancellation behavior---especially cancellation after partial
receipt---must be defined as a business rule before implementation.

## 3.8 Inventory adjustment

An adjustment is used when a physical count does not match the recorded
inventory.

Example:

-   System on-hand quantity: 20
-   Physical count: 18
-   Difference: -2

The adjustment should:

1.  Validate the variant and adjustment reason.
2.  Safely update the inventory balance.
3.  Insert an adjustment movement of -2.
4.  Preserve the reason and responsible user.
5.  Commit both changes together.

For a simple first version, an adjustment movement with a required
reason may be sufficient. If the business needs approval, review, or
multi-item stock counts, introduce dedicated inventory adjustment header
and item tables.

Do not allow staff to edit the on-hand balance directly without an
auditable adjustment.

------------------------------------------------------------------------

## 4. Important calculations

### Available inventory

``` text
available_quantity = on_hand_quantity - reserved_quantity
```

### Remaining sales quantity

For each sales order item:

``` text
remaining_to_release =
    ordered_quantity - SUM(sales_release_items.quantity_released)
```

### Remaining stock-order quantity

For each stock order item:

``` text
remaining_to_receive =
    ordered_quantity - SUM(stock_receipt_items.received_quantity)
```

### Sales order total

``` text
line_amount = unit_price * quantity
order_total = SUM(line_amount)
```

Use decimal/numeric types for money. Avoid floating-point arithmetic for
currency.

These totals can be stored as snapshots for reporting and historical
consistency, but the backend should validate that they agree with the
line items when creating or changing an order.

------------------------------------------------------------------------

## 5. Data integrity and transaction requirements

These are core correctness requirements, not optional polish.

### Quantity constraints

-   Ordered quantities must be positive.
-   Received quantities must be positive.
-   Released quantities must be positive.
-   On-hand inventory cannot become negative.
-   Reserved inventory cannot become negative.
-   Reserved inventory cannot exceed on-hand inventory.
-   Total received quantity cannot exceed the stock order quantity.
-   Total released quantity cannot exceed the sales order quantity.

### Concurrency

Two staff members may attempt to receive or release stock at the same
time.

Use PostgreSQL transactions with row-level locks
(`SELECT ... FOR UPDATE`) or carefully designed atomic conditional
updates. A read-then-write sequence without concurrency protection can
allow both requests to pass validation using the same old balance.

For receiving, protect the relevant stock order item totals and
inventory rows.

For releasing, protect the relevant sales order item totals and
inventory rows.

Redis should not be the source of truth for inventory correctness.
PostgreSQL must enforce the critical state changes.

### Atomic operations

The following operations should be atomic:

**Stock receiving** - Create receipt - Create receipt items - Increase
inventory - Create inventory movements - Update stock order status

**Sales release** - Create release - Create release items - Decrease
inventory - Decrease reserved quantities when applicable - Create
inventory movements - Update fulfillment status

If any critical operation fails, the transaction should roll back.

### Duplicate requests

Consider what happens if a client retries a request because of a timeout
after the server has already committed it. For important write
operations, consider an idempotency key or another duplicate-submission
protection strategy.

### Historical records

Do not casually delete transaction history.

-   Deactivate products and variants that should no longer be sold.
-   Preserve sales orders, payments, releases, stock orders, receipts,
    and movements.
-   Correct mistakes through explicit correction, void, reversal, or
    adjustment workflows.
-   Do not silently rewrite historical quantities or prices.

Retention, privacy, and legal requirements may require specific records
to be anonymized or deleted in some situations. The system's retention
policy should be confirmed with the business.

------------------------------------------------------------------------

## 6. Suggested implementation order

Implement and test one workflow at a time. A practical sequence is:

1.  **Catalog:** categories, products, variants, inventory
    initialization.
2.  **Sales order creation:** student selection, order header, order
    items, price snapshots.
3.  **Payment recording:** payment records and payment-state rules.
4.  **Stock procurement:** stock order header and items.
5.  **Stock receiving:** partial receipts, inventory increase, movement
    history.
6.  **Fulfillment calculation:** remaining quantities and availability.
7.  **Sales release:** partial releases, inventory decrease, movement
    history.
8.  **Adjustments:** auditable inventory corrections.
9.  **Reporting:** sales, payments, outstanding student orders, stock
    order progress, inventory balances, and movement history.

For each function, document:

-   Business rule
-   Flowchart and decision points
-   Records read
-   Records inserted
-   Records updated
-   Invariants that must remain true
-   Transaction boundary
-   Failure and concurrency cases
-   Tests for normal and edge cases

Do not diagram every line of code. Diagram the business workflow, state
transitions, database effects, and failure paths.

------------------------------------------------------------------------

## 7. Business decisions to confirm before finalizing implementation

The database can support many workflows, but the application must follow
the actual accounting office's policies. Confirm these points with the
client/staff:

1.  **Reservation timing:** Is stock reserved when an order is created,
    when it is paid, or at another point?
2.  **Payment rules:** Must an order be fully paid before release? Are
    partial payments allowed?
3.  **Refunds and cancellations:** How are payments refunded and orders
    cancelled? What happens if some items were already released?
4.  **Partial releases:** Can students collect available products in
    multiple visits? The current design supports this.
5.  **Stock order cancellation:** Can a stock order be cancelled after
    partial receipt? How is the outstanding quantity handled?
6.  **Receipt corrections:** What is the approved process when staff
    records an incorrect received quantity?
7.  **Price changes:** Can product prices change while an order is being
    created or after it has been saved?
8.  **Inventory opening balance:** How will existing physical stock be
    entered into the system at launch?
9.  **Authorization:** Which staff roles can create orders, accept
    payments, receive stock, release products, adjust inventory, or void
    transactions?
10. **Accounting documents:** What official receipts, invoices, or other
    documents must the system produce? Confirm requirements with the
    accounting office and qualified local advisers.

These are business rules, not details to guess during implementation.

------------------------------------------------------------------------

## 8. Final design principles

Keep these distinctions clear:

  Concept              What it represents
  -------------------- ------------------------------------------------
  Product              What the school sells
  Product variant      The separately identifiable stockable version
  Inventory            Current physical and reserved quantities
  Sales order          What a student purchased
  Sales order item     The specific product and quantity purchased
  Sales release        An actual handover event
  Sales release item   The exact quantity handed over
  Stock order          What the school requested from the main branch
  Stock order item     The specific variant and quantity requested
  Stock receipt        An actual delivery event
  Stock receipt item   The exact quantity physically received
  Inventory movement   An auditable physical stock change
  Payment              Money actually collected

**The most important rule:** preserve the original business event and
record what happened afterward as separate transaction records. Do not
overwrite the original order/request just to make the current remaining
quantity easier to display.

The current balance is useful, but the transaction history is what
explains how the system arrived at that balance.
