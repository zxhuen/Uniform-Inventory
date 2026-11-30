# School Sales, Procurement, and Inventory System

## Architecture, Database Decisions, and Business Workflows

**Document purpose:** Explain not only what the database contains, but
why the design evolved this way, which alternatives were considered,
what business rules the system must preserve, and which decisions still
require confirmation.

**Status:** Working architecture document. The latest DBML shared in the
conversation is treated as the current schema reference. Where that DBML
conflicts with an earlier design decision discussed in the conversation,
the conflict is called out instead of silently resolved.

------------------------------------------------------------------------

## 1. How the design evolved

The project initially looked like a straightforward inventory
application: maintain products, update stock, and record student
purchases. As the real workflow was examined, it became clear that the
system must represent several distinct business events:

1.  A student places an order.
2.  The school records the payment.
3.  The school checks whether all requested variants are physically
    available.
4.  If stock is insufficient, staff requests additional stock from the
    main branch.
5.  The main branch may deliver the requested stock in multiple batches.
6.  Staff records what physically arrived.
7.  Inventory is updated.
8.  Staff eventually hands the purchased products to the student.
9.  The system retains enough history to explain every stock change and
    transaction.

The key realization was that **a request, a payment, a physical
delivery, and a physical handover are different events**. They should
not be represented by one mutable record or one status field.

The design therefore separates: - what the student ordered from what the
student received; - what the school requested from the main branch from
what physically arrived; - the current inventory balance from the events
that changed it; - the sales order from the payment record; - the
catalog's current product information from the product information
captured at the time of sale.

This is why the schema grew beyond a small CRUD design. The additional
tables represent separate business concepts and histories, not merely
extra code organization.

## 2. Design principles

### 2.1 Preserve business events

Do not overwrite an original request to make it look like the final
outcome.

Examples: - Keep `ordered_quantity` as the quantity originally
requested. Record each actual delivery separately. - Keep the original
sales item quantity. Record handover events separately if the business
allows partial releases. - Keep the current inventory balance for
efficient reads, while retaining movements that explain how the balance
changed. - Keep the sale's price and product snapshots even if the
catalog changes later.

### 2.2 Separate independent state dimensions

Payment and fulfillment answer different questions.

-   Payment: Has the school collected the required money?
-   Fulfillment: Has the student received the products?

An order can be paid while waiting for stock. A single status must not
try to represent both dimensions.

### 2.3 Make the database protect important invariants

Application validation is necessary, but it is not sufficient for
concurrent business operations. Use PostgreSQL constraints and
transactions to protect critical rules. Use row-level locking or atomic
conditional updates where multiple staff members may act on the same
stock or order.

### 2.4 Keep models separate from business workflows

SQLAlchemy models describe tables, columns, foreign keys, constraints,
and ORM relationships. Services should implement workflows such as
creating an order, receiving stock, recording payment, reserving stock,
and releasing products. API routers should remain thin and should not
independently implement transaction rules.

### 2.5 Prefer the simplest model that represents the real workflow

Do not add generic attribute systems, supplier abstractions, extra
ledger tables, or approval workflows unless the actual business
requirements need them. Complexity should correspond to a real business
rule.

------------------------------------------------------------------------

## 3. Catalog design decisions

### 3.1 `categories` and `products`

**Decision:** Keep categories separate from products.

A category describes the broad kind of item, such as Uniforms, Books, or
Accessories. A product describes the item being sold, such as BMMA Polo
or BSIT Pants.

**Reasoning:** A strand and a category are not the same thing.
`Uniforms` answers "what kind of product is this?" while `BMMA` answers
"which academic program is this product associated with?"

A category should not be used as a substitute for a strand.

### 3.2 `products.strand`

The current DBML includes an optional `strand` on `products`.

The design discussion treated strand-specific product identities as
separate catalog products where appropriate. For example, BMMA Polo and
BSIT Polo can be distinct products rather than one generic Polo whose
strand is hidden in an arbitrary attribute.

For products that are not strand-specific, the product strand can be
null.

**Schema review item:** The current DBML also includes `strand` on
`product_variants`. Decide whether variant-level strand is truly needed
when the parent product already has a strand. If it is needed, document
whether it overrides, refines, or duplicates the parent value. Avoid two
sources of truth for the same attribute.

### 3.3 `product_variants`

**Decision:** Inventory is tracked at the variant level, not only at the
product level.

Examples: - BMMA Polo / Male / Small - BMMA Polo / Male / Medium - BMMA
Polo / Female / Medium

**How we arrived at it:** A product name alone does not identify the
physical stock unit. Male Medium and Female Medium may have different
stock counts. If inventory were tracked only against the parent product,
the system could not accurately tell which size or gender is available.

Each independently stocked combination therefore needs its own variant
and unique SKU.

The current DBML supports optional strand, gender, size, and color
attributes on a variant. It also gives each variant its own `unit_price`
and active flag.

**Design boundary:** Do not build a generic, unlimited product-attribute
engine unless future requirements justify it. The current explicit
columns are easier to understand and validate.

### 3.4 `sizes`

A separate `sizes` table provides a reusable size catalog and allows
variants to reference a size consistently. A nullable `size_id` supports
products that do not have sizes.

### 3.5 `product_price_history`

**Decision represented in the current DBML:** Keep historical price
records separately from the current variant price.

This allows the system to answer what price was effective during a
particular period and to preserve the history of price changes.

The current `product_variants.unit_price` appears to represent the
current price, while `product_price_history` stores dated historical
prices.

**Important implementation rule:** Define one authoritative process for
changing a price. When a price changes, the current price and the
history record must be updated consistently. Define how `effective_from`
and `effective_until` are maintained, and prevent overlapping effective
periods if the business requires a single price at any moment.

Sales items still need their own price snapshot. Price history is useful
for catalog pricing history; it is not a substitute for preserving the
exact price charged on an individual sale.

------------------------------------------------------------------------

## 4. Inventory design decisions

### 4.1 `inventory`: one balance per product variant

**Decision:** Each product variant has one inventory record.

The unique constraint on `inventory.product_variant_id` enforces one
balance row per variant.

The current DBML stores: - `on_hand_quantity`: physical quantity
currently held by the school; - `reserved_quantity`: quantity committed
to orders but still physically held; - `reorder_level`: threshold used
to identify when replenishment may be needed.

Available quantity is derived:

``` text
available_quantity = on_hand_quantity - reserved_quantity
```

**Why not store `available_quantity` too?** It is derivable from the
other two values. Storing all three creates another value that can
become inconsistent. Calculate it when needed, or expose it as a
query/property if appropriate.

### 4.2 Reservation is not a physical movement

A reservation changes how much stock is available for another order, but
the products have not physically entered or left the school.

Therefore: - reservation changes `reserved_quantity`; - receiving
changes `on_hand_quantity`; - release changes `on_hand_quantity` and,
when applicable, `reserved_quantity`; - reservation alone does not
create an `inventory_movements` row.

The exact moment when stock becomes reserved remains a business policy
to confirm: order creation, payment, or another event.

### 4.3 `inventory_movements`: current balance versus history

**Decision:** Keep both a current balance table and an inventory
movement history.

They answer different questions:

-   `inventory` answers: "How much stock do we have now?"
-   `inventory_movements` answers: "What physical event changed the
    stock, by how much, and who recorded it?"

Examples: - Receive 20 units: `stock_in`, quantity `+20`. - Release 6
units: `sale`, quantity `-6`. - Record 2 missing units: `adjustment`,
quantity `-2`. - Find 3 additional units: `adjustment`, quantity `+3`.

Positive quantities increase physical stock. Negative quantities
decrease it.

**Why not just update the inventory number?** A direct update would show
the new balance but would not explain why it changed. Movement history
makes discrepancies, corrections, and staff actions traceable.

**Why not calculate the current balance only by summing all movements?**
A ledger-only design can be valid, but it makes common current-stock
reads more expensive and requires every read to aggregate history. The
chosen design keeps a current balance for operational queries and a
movement history for traceability. The two must be updated in the same
transaction.

### 4.4 Inventory adjustments

Staff should not freely edit `on_hand_quantity` without an auditable
reason. A correction should update the balance and create an
`adjustment` movement atomically, recording the responsible user and
reason.

A dedicated adjustment header/items workflow is not in the current
schema. Add one only if the business needs multi-item stock counts,
approval, or review workflows.

------------------------------------------------------------------------

## 5. Sales design decisions

### 5.1 `sales_orders` and `sales_order_items`

**Decision:** Use an order header and separate order item rows.

A sales order represents the student's complete purchase. Each sales
item represents one product variant and quantity within that purchase.

Example:

  Product variant                Quantity
  ---------------------------- ----------
  BMMA Polo / Male / Medium            10
  BMMA Pants / Male / Medium           10

The header stores order-level information such as the student, staff
creator, reference number, total, payment status, and fulfillment
status.

The item rows store the individual variants and quantities.

The current DBML has a unique constraint on
`(sales_order_id, product_variant_id)`, meaning one row per variant per
order. If the same variant is selected more than once in the UI, combine
its quantities before inserting or update the existing item within the
order.

### 5.2 Historical snapshots on sales items

**Decision:** Preserve product and price information as it was when the
sale was created.

The current DBML includes snapshots for product name, SKU, strand,
gender, size, and unit price.

**Reasoning:** Catalog data can change. A product may be renamed, a SKU
may change, or the current price may increase. Historical sales must
remain understandable and must not silently change because the catalog
was edited.

The original ordered quantity must also remain unchanged. Do not
overwrite it with a remaining-to-release quantity. Remaining quantities
should be calculated from the original order and the recorded release
history, if partial releases are supported.

### 5.3 `sales_payments`

**Decision:** Keep payments as transaction records linked to the sales
order instead of treating payment as only a field on the order.

This records how much was collected, how it was paid, who received it,
and when it was received.

The current DBML's `payment_status` enum contains `unpaid` and `paid`,
and the comments describe full payment per order. The payment table
itself can technically contain multiple payment rows, but the business
rule currently assumes full payment per order.

**Do not silently add partial-payment behavior.** If partial payments
are required, define the rules first, add an appropriate status such as
`partially_paid`, and derive or validate payment status against the sum
of payment records.

Refunds and payment corrections need explicit workflows. Do not erase a
collected payment merely to hide a mistake.

### 5.4 Payment and fulfillment are independent

A paid order can still be awaiting stock. Payment does not prove that
the student received the products.

The current fulfillment states are: - `awaiting_stock` -
`partially_released` - `ready_for_pickup` - `released`

These states describe fulfillment progress, not payment.

### 5.5 Sales release design: decision conflict to resolve

The discussion reached an important workflow question.

**Earlier design direction discussed:** The order should not be marked
`released` until all ordered products have been handed over. Under an
all-at-once handover workflow, a single `sales_releases` record per
order may be enough, and `sales_release_items` may be unnecessary.

**Current DBML direction:** The latest DBML still contains: -
`partially_released` in `fulfillment_status`; - `sales_release_items`; -
`quantity_released` on each release item.

That structure supports recording item-level quantities and potentially
multiple/partial handovers.

These two designs are not identical. Before implementation, confirm the
actual accounting-office workflow:

**Option A --- all-at-once release** - A student receives the complete
order in one handover. - `sales_releases` records the completed
handover. - `sales_order_id` should be unique in `sales_releases` if
there can be only one release per order. - `sales_release_items` is
unnecessary unless the business needs item-level handover detail. -
`partially_released` is not a valid state and should be removed from the
enum.

**Option B --- partial release** - A student may collect available
products over multiple visits. - Keep `sales_release_items` to record
exactly which order-item quantities were handed over at each event. - A
sales order can have multiple release events. - The backend must prevent
cumulative released quantities from exceeding ordered quantities. -
`partially_released` is a meaningful fulfillment state.

Do not implement both assumptions at once. The current DBML is Option B,
while the earlier discussion leaned toward Option A. This is an explicit
decision still requiring confirmation.

### 5.6 `sales_releases` and inventory movement linkage

A release is the physical handover event. Inventory should decrease when
products physically leave the school's custody, not merely when an order
is created or paid.

The latest DBML links `inventory_movements.sales_order_item_id` to
`sales_order_items.id`. If partial release is selected, consider whether
this source link is sufficiently precise to identify each individual
release event. A movement linked to a release item would provide a more
direct event-level reference. If all-at-once release is selected, the
current order-item link may be adequate for the chosen workflow.

This is a schema decision to review, not something to change silently.

------------------------------------------------------------------------

## 6. Procurement and receiving design decisions

### 6.1 `stock_orders` and `stock_order_items`

**Decision:** A stock order represents what the school requests from the
main branch. It does not represent stock that has arrived.

A stock order has a header and item rows. Each item identifies a product
variant and the original requested quantity.

The current DBML has a unique constraint on
`(stock_order_id, product_variant_id)`, so each variant appears once per
stock order.

**Why keep procurement separate from inventory?** Creating a request
must not increase physical stock. The school cannot sell or release
stock that has only been requested.

### 6.2 Why `stock_receipts` and `stock_receipt_items` exist

This design came from considering a concrete case:

The school requests: - 20 BMMA uniforms; - 20 BSIT uniforms.

The main branch does not deliver everything at once. It sends 10 BSIT
uniforms first.

If the system only had `stock_orders`, it would have no reliable way to
distinguish what was requested from what actually arrived. Overwriting
the requested quantity would destroy the original request.

The chosen structure records: - the original request in `stock_orders`
and `stock_order_items`; - each actual delivery in `stock_receipts` and
`stock_receipt_items`.

After the first delivery:

  Variant          Ordered   Received so far   Remaining
  -------------- --------- ----------------- -----------
  BMMA uniform          20                 0          20
  BSIT uniform          20                10          10

A later delivery creates another receipt. The original ordered
quantities remain unchanged.

This supports partial deliveries and makes it possible to answer what
was requested, what arrived in each batch, and what remains outstanding.

### 6.3 Stock-order status

The current enum is: - `ordered` - `partially_received` - `received` -
`cancelled`

The status should be derived or updated from receipt totals and
cancellation rules: - `ordered`: no quantity has been received; -
`partially_received`: some quantity has arrived, but some remains
outstanding; - `received`: all required quantities have arrived; -
`cancelled`: cancellation has been approved under the business rules.

Cancellation after partial receipt still needs a defined policy. Do not
assume that cancellation deletes the receipt history or reverses stock
already physically received.

### 6.4 No supplier table for the current workflow

The current workflow is a request to the school's main branch, not a
general purchasing platform with multiple external suppliers.

Therefore, a supplier table was intentionally not included in the
current design. Add one only if the school later needs to manage
multiple suppliers, supplier contacts, supplier terms, or
supplier-specific purchasing history.

------------------------------------------------------------------------

## 7. Users, students, and operational records

### 7.1 `users`

The existing users table represents staff/application accounts. Other
records reference it to identify who created an order, received a
payment, accepted stock, released products, or recorded an adjustment.

Do not create a duplicate staff table if the existing user model already
serves this role.

### 7.2 `students`

Students are separate from application users. A student is the customer
associated with a sales order; the staff user is the person operating
the system.

The student's current strand can help staff select products, but
historical sales item snapshots preserve the product details that were
sold.

### 7.3 Audit responsibility

For important operational events, preserve the responsible user where
the schema provides it. This helps answer who created the order, who
accepted payment, who received stock, and who performed a release or
adjustment.

------------------------------------------------------------------------

## 8. Current schema inventory

The latest DBML contains the following tables:

  -------------------------------------------------------------------------
  Area                    Table                     Responsibility
  ----------------------- ------------------------- -----------------------
  Identity                `users`                   Staff/application
                                                    accounts

  Student records         `students`                Student information

  Catalog                 `categories`              Broad product grouping

  Catalog                 `products`                Catalog-level products

  Catalog                 `sizes`                   Reusable size values

  Catalog                 `product_variants`        Independently stocked
                                                    variants

  Catalog                 `product_price_history`   Historical variant
                                                    prices

  Inventory               `inventory`               Current on-hand and
                                                    reserved balances

  Sales                   `sales_orders`            Student purchase header

  Sales                   `sales_order_items`       Purchased variants and
                                                    snapshots

  Sales                   `sales_payments`          Money collected

  Fulfillment             `sales_releases`          Physical handover event

  Fulfillment             `sales_release_items`     Item quantities handed
                                                    over, if partial
                                                    release is supported

  Procurement             `stock_orders`            Request sent to main
                                                    branch

  Procurement             `stock_order_items`       Variants and quantities
                                                    requested

  Receiving               `stock_receipts`          Actual delivery event

  Receiving               `stock_receipt_items`     Quantities physically
                                                    received

  Audit                   `inventory_movements`     Physical stock changes
  -------------------------------------------------------------------------

The table count is not a quality target. Each table should remain only
if it represents a distinct entity, event, or history that the business
needs.

------------------------------------------------------------------------

## 9. Main workflows

### 9.1 Product setup

1.  Staff creates or selects a category.
2.  Staff creates a product.
3.  Staff creates the independently stocked variants.
4.  Each variant receives a unique SKU and applicable attributes.
5.  The system creates one inventory row for each tracked variant.
6.  The system establishes the initial price and, where required, its
    price-history record.

Products and variants referenced by historical transactions should
generally be deactivated rather than deleted.

### 9.2 Creating a student sales order

1.  Staff selects a student.
2.  Staff selects product variants and quantities.
3.  The backend validates that variants are active and quantities are
    positive.
4.  The backend obtains the applicable price.
5.  The backend creates the sales-order header and item rows.
6.  The backend stores product and price snapshots.
7.  The backend calculates line amounts and the order total.
8.  The backend applies the confirmed reservation policy.
9.  The transaction commits.

Creating an order is not a physical sale movement. Stock leaves
inventory when it is handed over, not merely when the order is entered.

### 9.3 Recording payment

1.  Staff opens the order.
2.  The backend validates the order and payment rules.
3.  Staff records the amount, payment method, and any reference.
4.  The backend creates a payment record.
5.  The backend updates or derives payment status according to the
    confirmed payment policy.
6.  The transaction commits.

Payment and fulfillment remain separate.

### 9.4 Creating a stock order

1.  Staff identifies variants that need replenishment.
2.  Staff creates a stock-order header.
3.  Staff adds one stock-order item per variant.
4.  The system stores the original requested quantities.
5.  The order begins in the `ordered` state.

No inventory is added at this point.

### 9.5 Receiving stock

For each receipt: 1. Lock or safely validate the stock order and
relevant stock-order items. 2. Calculate the outstanding quantity for
each item. 3. Validate that receipt quantities are positive and do not
exceed the outstanding quantity. 4. Create the receipt header. 5. Create
receipt-item rows for the actual quantities received. 6. Increase the
corresponding inventory `on_hand_quantity`. 7. Create positive
`stock_in` movement records linked to the receipt items. 8. Recalculate
the stock-order status. 9. Commit the transaction.

If any critical step fails, roll back the entire operation.

### 9.6 Releasing products to a student

The exact release workflow depends on the unresolved all-at-once versus
partial-release decision in Section 5.5.

Regardless of that choice: 1. Validate the order and its fulfillment
state. 2. Validate that the products are physically available and
satisfy the reservation policy. 3. Protect the relevant order and
inventory rows against concurrent operations. 4. Record the actual
handover. 5. Decrease physical on-hand stock. 6. Decrease reserved stock
where applicable. 7. Create negative `sale` inventory movements. 8.
Update fulfillment status. 9. Commit all related changes together.

Do not decrease inventory when an order is merely created or paid.

### 9.7 Inventory adjustment

1.  Staff performs or records a physical count.
2.  The backend compares the count with the recorded balance.
3.  The backend validates the adjustment and requires an explanation.
4.  The backend updates inventory.
5.  The backend inserts a signed `adjustment` movement.
6.  Both changes commit together.

------------------------------------------------------------------------

## 10. Data integrity and transaction rules

These rules must remain true regardless of which API endpoint calls the
service.

### 10.1 Quantity invariants

-   Ordered quantities must be positive.
-   Received quantities must be positive.
-   Released quantities must be positive.
-   On-hand quantity must not become negative.
-   Reserved quantity must not become negative.
-   Reserved quantity must not exceed on-hand quantity.
-   Cumulative received quantity must not exceed the ordered quantity,
    except where an explicitly approved over-receipt policy exists.
-   Cumulative released quantity must not exceed the ordered quantity.
-   A stock receipt item must belong to the stock order referenced by
    its receipt.
-   A release item must belong to the sales order referenced by its
    release.

The last two rules are cross-record consistency rules and may require
service validation, database constraints, or both.

### 10.2 Atomic operations

**Stock receiving** should be one database transaction: - create
receipt; - create receipt items; - increase inventory; - create
inventory movements; - update stock-order status.

**Sales release** should be one database transaction: - create release
records; - create release items if the selected design uses them; -
decrease inventory; - decrease reserved quantities when applicable; -
create inventory movements; - update fulfillment status.

If a critical operation fails, roll back all of its database changes.

### 10.3 Concurrency

Two staff members may attempt to receive or release stock at nearly the
same time. A read-then-write sequence without concurrency protection can
allow both requests to validate against the same old balance.

Use PostgreSQL transactions with row-level locks such as
`SELECT ... FOR UPDATE`, or carefully designed atomic conditional
updates.

For receiving, protect the relevant stock-order item totals and
inventory rows.

For releasing, protect the relevant sales-order item totals and
inventory rows.

Lock rows in a consistent order where possible to reduce deadlock risk.
Keep transactions short and do not hold database locks while waiting for
external API calls.

PostgreSQL is the source of truth for inventory correctness. Redis may
help with coordination or performance, but it must not replace database
constraints and transactional protection.

### 10.4 Duplicate requests and idempotency

A client may retry a request after a timeout even though the server
already committed it. Important write operations such as payment
recording, stock receiving, and sales release should be assessed for
idempotency.

Use an idempotency key or another durable duplicate-submission strategy
where duplicate execution would create a second payment, receipt,
release, or inventory movement.

### 10.5 Historical records and deletion

Do not casually delete transaction history.

-   Deactivate products and variants that should no longer be sold.
-   Preserve sales orders, payments, releases, stock orders, receipts,
    and inventory movements.
-   Correct mistakes through explicit void, reversal, correction, or
    adjustment workflows.
-   Do not silently rewrite historical quantities or prices.

Retention, privacy, and legal requirements may require specific records
to be anonymized or deleted. Confirm the applicable policy with the
business.

------------------------------------------------------------------------

## 11. Database and SQLAlchemy implementation guidance

The model layer should represent the agreed schema, not implement the
business workflow.

Recommended conventions: - SQLAlchemy 2.0 typed declarative mappings
using `Mapped[]` and `mapped_column()`. - One model per Python file. - A
shared declarative `Base` and existing database/session configuration. -
Explicit foreign keys, unique constraints, indexes, and check
constraints where appropriate. - `Numeric(10, 2)` or the specified
numeric precision for money; never use floating-point types for
currency. - Python enum classes whose stored PostgreSQL values match the
DBML enum strings. - `server_default` for defaults that should be
enforced by the database; `default` for SQLAlchemy-side defaults. -
Bidirectional `relationship()` definitions with `back_populates` where
navigation is useful on both sides. A one-to-many parent collection uses
a list annotation; the child-side many-to-one relationship is scalar. -
Avoid unnecessary cascade deletes on financial and historical records. -
Avoid circular imports by using string relationship targets and a
central model import module where appropriate.

Keep the responsibilities separate: - **Models:** table structure and
ORM relationships. - **Repositories:** reusable database query
operations, if the project benefits from them. - **Services:** business
rules, validation, transaction boundaries, and state transitions. -
**API routers:** request/response handling and delegation to services.

Do not create abstractions merely to make the folder structure look
sophisticated. Add them when they make a real responsibility clearer.

------------------------------------------------------------------------

## 12. Schema checks against the latest DBML

The latest DBML should be checked for the following:

### Constraints already represented in the DBML

-   `users.email` is unique.
-   `categories.name` is unique.
-   `product_variants.sku` is unique.
-   `inventory.product_variant_id` is unique.
-   `(sales_order_id, product_variant_id)` is unique in
    `sales_order_items`.
-   `(stock_order_id, product_variant_id)` is unique in
    `stock_order_items`.
-   `product_price_history` has an index on
    `(product_variant_id, effective_from)`.
-   Foreign keys connect catalog, inventory, sales, procurement,
    receiving, and users.

### Corrections and design questions

1.  **Fulfillment default mismatch:** The latest DBML enum does not
    contain `pending`, but `sales_orders.fulfillment_status` was shown
    with default `pending`. Change the default to `awaiting_stock`, or
    add a `pending` enum value only if the business explicitly needs it.
2.  **Release workflow conflict:** The earlier all-at-once decision
    conflicts with the latest `sales_release_items` table and
    `partially_released` state. Resolve Section 5.5 before
    implementation.
3.  **Release uniqueness:** If all-at-once release is selected, enforce
    one release per sales order with a unique constraint on
    `sales_releases.sales_order_id`. If partial release is selected, do
    not make it unique.
4.  **Variant strand duplication:** Decide whether `products.strand` and
    `product_variants.strand` are both necessary and define their
    meaning.
5.  **Price authority:** Define how `product_variants.unit_price` and
    `product_price_history` are kept synchronized.
6.  **Payment cardinality:** The current comments assume full payment
    per order, while the schema allows multiple payment rows. Confirm
    whether one payment or multiple collections are allowed.
7.  **Movement source:** The latest DBML uses `sales_order_item_id` for
    sale movements. If partial releases are supported, assess whether
    movement history should link directly to the release item to
    identify the exact handover event.
8.  **Database checks:** Consider check constraints for positive
    order/receipt/release quantities and nonnegative inventory values.
    Cross-row cumulative limits still need transactional service logic
    or a carefully designed database mechanism.
9.  **Timestamp consistency:** Use a consistent timezone-aware timestamp
    policy across the application and database.
10. **Enum storage:** Ensure SQLAlchemy stores enum `.value` strings
    matching the PostgreSQL enum labels.

These are review items. Do not silently alter the business model during
ORM implementation.

------------------------------------------------------------------------

## 13. Decisions still requiring confirmation from the accounting office

The database design cannot determine business policy by itself. Confirm:

1.  **Reservation timing:** Is stock reserved at order creation, after
    payment, or at another point?
2.  **Payment requirement:** Must an order be fully paid before products
    can be released?
3.  **Partial payments:** Are partial payments allowed, or is each order
    paid in full?
4.  **Refunds and cancellations:** How are payments refunded and orders
    cancelled? What if some products have already been handed over?
5.  **Release workflow:** Can students collect products over multiple
    visits, or must the complete order be handed over at once?
6.  **Stock-order cancellation:** Can a stock order be cancelled after a
    partial delivery?
7.  **Over-receiving:** Can the main branch send more than the requested
    quantity, and what approval is required?
8.  **Receipt correction:** What is the process for correcting an
    incorrectly recorded delivery?
9.  **Price changes:** Can prices change while an order is being created
    or after it is saved?
10. **Opening inventory:** How will existing physical stock be entered
    at launch?
11. **Authorization:** Which staff may create orders, accept payments,
    receive stock, release products, adjust inventory, or void
    transactions?
12. **Accounting documents:** What receipts, invoices, or official
    documents must be generated?

Record the answers as business decisions before implementing the
affected workflows.

------------------------------------------------------------------------

## 14. Recommended implementation sequence

Implement one complete workflow at a time and test it before moving on.

1.  **Catalog:** categories, products, sizes, variants, price history.
2.  **Inventory initialization:** one inventory row per tracked variant
    and opening balances.
3.  **Sales order creation:** student selection, order header, items,
    price snapshots.
4.  **Payment recording:** payment records and payment-state rules.
5.  **Procurement:** stock-order header and items.
6.  **Receiving:** partial receipts, inventory increases, movement
    history.
7.  **Fulfillment calculation:** available stock, reservations,
    remaining quantities, and status transitions.
8.  **Sales release:** implement only after the all-at-once versus
    partial-release rule is confirmed.
9.  **Adjustments:** auditable inventory corrections.
10. **Reporting:** inventory balances, sales, payments, unfulfilled
    orders, stock-order progress, and movement history.

For every feature, prepare: - business requirement; - data model
impact; - flowchart and decision points; - records read, inserted, and
updated; - invariants that must remain true; - transaction boundary; -
concurrency and duplicate-request cases; - failure/rollback behavior; -
tests for normal and edge cases; - design rationale and rejected
alternatives.

Do not diagram every line of code. Diagram the business workflow, state
transitions, database effects, and failure paths.

------------------------------------------------------------------------

## 15. Decision record: why the architecture is structured this way

  -----------------------------------------------------------------------
  Decision                Reason                  Consequence / trade-off
  ----------------------- ----------------------- -----------------------
  Separate category from  Category and            More explicit catalog
  product                 strand/product identity structure
                          answer different        
                          questions               

  Use product variants    Different               Each stockable
                          sizes/genders/colors    combination needs a SKU
                          may have independent    and inventory row
                          stock                   

  Track inventory per     Stock availability must Inventory queries
  variant                 be precise              operate on variant IDs

  Keep `on_hand` and      Physical stock and      Reservation updates
  `reserved`              committed stock are     must be transactional
                          different               

  Derive available        Avoid storing a         Calculate
  quantity                redundant balance       `on_hand - reserved`

  Keep inventory          Current balance alone   Every physical stock
  movements               cannot explain changes  change must write a
                                                  movement

  Separate sales header   One purchase can        Order creation writes
  and items               contain multiple        multiple rows
                          products                

  Store sales snapshots   Catalog data and prices Historical sales retain
                          can change              their original details

  Separate payment        A payment is a          Payment status must
  records                 financial event, not    agree with payment
                          merely an order flag    policy

  Separate procurement    A request is not proof  A stock order does not
  from receiving          of delivery             increase inventory

  Use receipt headers and Deliveries can arrive   Track actual received
  items                   in batches and contain  quantities per delivery
                          multiple variants       

  Avoid a supplier table  Current workflow is     Revisit if multiple
  for now                 with one main branch    suppliers become real
                                                  requirements

  Use database            Related records must    Requires careful
  transactions for        not become partially    locking and rollback
  receiving/release       updated                 handling

  Preserve transaction    Business records need   Prefer deactivation,
  history                 traceability            voids, reversals, and
                                                  adjustments over
                                                  deletion
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 16. Final architecture summary

The system is organized around separate business events:

  -----------------------------------------------------------------------
  Concept                             Meaning
  ----------------------------------- -----------------------------------
  Product                             What the school sells

  Product variant                     The independently identifiable
                                      stockable version

  Inventory                           Current physical and reserved
                                      quantities

  Sales order                         What a student purchased

  Sales order item                    The specific variant and quantity
                                      purchased

  Payment                             Money actually collected

  Sales release                       The physical handover event

  Sales release item                  The quantity handed over for a
                                      specific order item, if partial
                                      release is supported

  Stock order                         What the school requested from the
                                      main branch

  Stock order item                    The variant and quantity requested

  Stock receipt                       An actual delivery event

  Stock receipt item                  The quantity physically received
                                      for a requested item

  Inventory movement                  An auditable physical stock change
  -----------------------------------------------------------------------

**Core rule:** preserve the original business event and record what
happened afterward as separate transaction records. Do not overwrite the
original order or request just to make the current remaining quantity
easier to display.

The current balance is useful. The history explains how the system
arrived at that balance. The business rules and database transactions
keep both trustworthy.
