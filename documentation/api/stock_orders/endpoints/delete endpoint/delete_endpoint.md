# Delete (deactivate) stock order endpoint

Use a soft delete so the order and its item, receipt, and inventory history
remain available for audit. In this design, `is_active` controls whether an
order appears in the normal stock-order list; it does not change the order's
business status.

## Contract

- **Method and path:** `DELETE /stock-orders/{stock_order_id}`
- **Authentication:** Required; a valid bearer token is required.
- **Success:** `200 OK` with `{"detail": "Stock order deactivated successfully."}`
- **Missing order:** `404 Not Found`.
- **Database failure:** Roll back and return `500 Internal Server Error`.
- **Repeated delete:** Idempotent; an already inactive order returns the same
  successful response.

`stock_orders.is_active` defaults to `true`. The normal `GET /stock-orders`
list returns active orders only. An explicit history view or include-inactive
filter can be added if users need to review archived orders.

## Flow

```mermaid
flowchart TD
    A[Client sends DELETE /stock-orders/stock_order_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Find stock order and lock row for update]
    E --> F{Stock order found?}
    F -- No --> G[Return 404 Not Found]
    F -- Yes --> H{Already inactive?}
    H -- Yes --> J[Return 200 OK success message]
    H -- No --> I[Set is_active to false]
    I --> K[Commit transaction]
    K --> L{Commit succeeds?}
    L -- No --> M[Rollback and return 500 Internal Server Error]
    L -- Yes --> J
```

Deactivation does not delete `stock_order_items`, receipts, receipt items, or
inventory movements, and does not change `status` to `cancelled`. Use the
existing `cancelled` status for the business action of cancelling an order;
keep that separate from hiding an order from active lists.