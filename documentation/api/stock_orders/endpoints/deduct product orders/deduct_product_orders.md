# Receive stock-order items

When goods arrive, the frontend should submit the quantity actually received
for each stock-order item. That quantity is deducted from the item's
**remaining-to-receive** quantity and added to inventory. It must not be
deducted from on-hand inventory.

## Contract

- **Method and path:** `POST /stock-orders/{stock_order_id}/receipts`
- **Authentication:** Required; use the authenticated user as `received_by`.
- **Required header:** `Idempotency-Key` (1–100 characters). Reuse the same
  key only when retrying the exact same request.
- **Request:** At least one item, each containing a `stock_order_item_id` and a
  positive `received_quantity`. Include only items received in this delivery;
  omitted order items remain unchanged. An optional `notes` field can record
  delivery details.
- **Success:** `201 Created` with the receipt and its received items.
- **Invalid request or quantity exceeding the remaining amount:** `422 Unprocessable Entity`.
- **Missing order or item:** `404 Not Found`.
- **Cancelled order or idempotency key reused with different request data:** `409 Conflict`.
- **Retry with the same key and request data:** Return the original receipt without changing inventory again.
- **Database failure:** Roll back all changes and return `500 Internal Server Error`.

Example request for a partial delivery:

```json
{
  "items": [
    {
      "stock_order_item_id": 41,
      "received_quantity": 3
    },
    {
      "stock_order_item_id": 42,
      "received_quantity": 1
    }
  ],
  "notes": "First delivery"
}
```

Send the idempotency key as a request header, for example:

```http
Idempotency-Key: delivery-2026-001
```

For each item, calculate:

```text
remaining_quantity = ordered_quantity - sum(previously received_quantity)
```

Accept a submitted quantity only when it is positive and no greater than the
remaining quantity. The order item can be received over multiple deliveries,
but the total received quantity must never exceed the ordered quantity.

## Flow

```mermaid
flowchart TD
    A[Client submits receipt quantities and Idempotency-Key] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate request has at least one item and positive integer quantities]
    E --> F{Request valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Begin database transaction]
    H --> I[Lock stock order and its order items]
    I --> J{Order exists?}
    J -- No --> K[Rollback and return 404 Not Found]
    J -- Yes --> L[Check request idempotency key]
    L --> M{Key was already processed?}
    M -- Yes --> N{Request data matches original?}
    N -- Yes --> O[Return original receipt without applying quantities again]
    N -- No --> P[Return 409 Conflict]
    M -- No --> Q{Order status is cancelled?}
    Q -- Yes --> R[Rollback and return 409 Conflict]
    Q -- No --> S[Lock stock order items]
    S --> T{Each item belongs to this order?}
    T -- No --> U[Rollback and return 404 Not Found]
    T -- Yes --> V[Calculate remaining quantity per item from prior receipts]
    V --> W{Every quantity is within its remaining amount?}
    W -- No --> X[Rollback and return 422 Unprocessable Entity]
    W -- Yes --> Y[Lock existing inventory records]
    Y --> Z{All inventory records exist?}
    Z -- No --> AA[Rollback and return 500 Internal Server Error]
    Z -- Yes --> AB[Create stock receipt header and receipt items]
    AB --> AC[Increase inventory on-hand by received quantities]
    AC --> AD[Create stock-in movements linked to receipt items]
    AD --> AE{All order items fully received?}
    AE -- Yes --> AF[Set order status to received]
    AE -- No --> AG[Set order status to partially_received]
    AF --> AH[Commit transaction]
    AG --> AH
    AH --> AI{Commit succeeds?}
    AI -- No --> AJ[Rollback and return 500 Internal Server Error]
    AI -- Yes --> AK[Return 201 Created with receipt details]
```

The receipt, receipt items, inventory changes, inventory movements, and order
status update must commit or roll back together. Locking the order and its items
prevents concurrent deliveries from both accepting the same remaining
quantity. The idempotency key is stored uniquely on the receipt; reusing a key
with different order, item quantities, or notes is rejected.

The normal `GET /stock-orders` response includes each order's receipt headers
and their receipt-item details. Each order item also reports its total
`received_quantity` and `remaining_quantity`.

`is_active` is an archive/list-visibility flag, not a cancellation status.
Receiving a non-cancelled order should remain possible even if it is inactive;
cancelled orders should not accept new receipts. If an order is deactivated
before all quantities arrive, users may need an explicit way to find it for
receiving.