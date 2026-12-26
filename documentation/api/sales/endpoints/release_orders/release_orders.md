# Create Sales Release (with items)

Proposed flow for recording a physical product handover for a sales order. The
client submits the order id and the list of `product_id` / `quantity` pairs
being released. The server maps each product to its sales-order item, records
the release and release items, deducts inventory, and updates the order's
`fulfillment_status`.

## Proposed contract (example)

- **Method and path:** `POST /sales-orders/{sales_order_id}/releases`
- **Authentication:** Required (Bearer token). `released_by` is taken from the
  authenticated user.
- **Success:** `201 Created` with the created release (header, released items,
  and updated order `fulfillment_status`).
- **Validation errors:** `422 Unprocessable Entity` (empty items, duplicate
  `product_id`, non-positive quantity, quantity exceeding the item's remaining
  quantity, or insufficient inventory).
- **Not found:** `404 Not Found` (sales order does not exist, or a submitted
  `product_id` is not part of that sales order).
- **Conflict:** `409 Conflict` (optional, e.g. concurrent release conflict or
  order already fully released, depending on final error mapping).
- **Server error:** `500 Internal Server Error` on unexpected failures
  (transaction rolled back).

### Request body (example)

```json
{
  "items": [
    {
      "product_id": 10,
      "quantity": 2
    },
    {
      "product_id": 11,
      "quantity": 1
    }
  ],
  "notes": "First partial release"
}
```

Notes:
- `product_id` is resolved to the matching `sales_order_item_id` using the
  order's items. `sales_order_items` already has a unique constraint on
  `(sales_order_id, product_id)`, so one product maps to one order item.
- `sales_release_items` stores `sales_order_item_id` and `quantity_released`;
  the frontend only needs to send `product_id` and `quantity`.
- `sales_releases.released_by` comes from the authenticated user.
- `notes` is optional.
- `fulfillment_status` is derived after the release is applied:
  - All order items have `total_released == quantity` -> `released`
  - Otherwise -> `partially_released`
- Set `sales_orders.released_at` when the order becomes fully `released`.

### Quantity calculation

For each order item:

```text
remaining_quantity = ordered_quantity - sum(previous quantity_released)
```

A release request is valid only when every submitted quantity is positive and
does not exceed that item's remaining quantity. The cumulative released
quantity must never exceed the ordered quantity.

## Endpoint flow (Mermaid)

```mermaid
flowchart TD
    A[Client sends POST /sales-orders/{sales_order_id}/releases with Bearer token, items, optional notes] --> B[Authenticate user]
    B --> C{Authenticated?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Parse and validate request body]
    E --> F{items non-empty, product_id and quantity are valid, no duplicate product_id?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Begin database transaction]
    H --> I[Lock sales order and its sales order items]
    I --> J{Sales order exists?}
    J -- No --> K[Rollback and return 404 Not Found]
    J -- Yes --> L[Load existing release quantities per sales order item]
    L --> M{Every requested product_id belongs to this sales order?}
    M -- No --> N[Rollback and return 404 Not Found]
    M -- Yes --> O[Calculate remaining quantity per order item]
    O --> P{Every requested quantity is positive and <= remaining quantity?}
    P -- No --> Q[Rollback and return 422 Unprocessable Entity]
    P -- Yes --> R[Lock inventory records for the requested products]
    R --> S{All inventory records exist and on_hand_quantity >= requested quantity?}
    S -- No --> T[Rollback and return 422 Unprocessable Entity]
    S -- Yes --> U[Insert sales_releases header with released_by = current user]
    U --> V[Insert sales_release_items with sales_order_item_id and quantity_released]
    V --> W[Decrease inventory on_hand_quantity by released quantity; decrease reserved_quantity if reserved]
    W --> X[Insert inventory_movements rows with type = sale and negative quantity, linked to sales_order_item_id]
    X --> Y[Recalculate total released quantity for every sales order item]
    Y --> Z{All order items fully released?}
    Z -- Yes --> AA[Set fulfillment_status = released and released_at = now]
    Z -- No --> AB[Set fulfillment_status = partially_released]
    AA --> AC[Commit transaction]
    AB --> AC
    AC --> AD{Commit succeeds?}
    AD -- No --> AE[Rollback and return 500 Internal Server Error]
    AD -- Yes --> AF[Return 201 Created with release details and updated fulfillment status]
```

## Transaction and concurrency rules

- The release header, release items, inventory reductions, inventory movements,
  and order status update must commit or roll back together.
- Lock the sales order and its order items before reading prior release
  quantities so two concurrent requests cannot both release more than the
  remaining quantity.
- Lock inventory rows before deducting quantities to prevent negative stock.

## Decisions to confirm

- **Reserved quantity:** should a release always decrement `reserved_quantity`
  when stock was reserved, or only deduct `on_hand_quantity` for now? The
  architecture notes describe decrementing reserved stock only if the quantity
  had been reserved.
- **Payment gating:** payment and fulfillment are independent in the current
  design, so this flow does not require `payment_status = paid` unless that
  rule is explicitly added.
- **Stock requirement:** should a release require sufficient `on_hand_quantity`
  and reject with `422` when unavailable, or is manual override allowed?
- **Idempotency:** `sales_releases` currently has no idempotency key column.
  Retried requests could create duplicate releases unless an idempotency key is
  added or the client prevents duplicate submission.
- **Status overwrite:** a `ready_for_pickup` order becomes `partially_released`
  after a partial release and `released` after a complete release, per the
  requested rule.
