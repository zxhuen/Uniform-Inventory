# Create Sales Order endpoint (with items)

Proposed flow for creating a sales order with line items. The client submits the student and item list; the server authenticates the user, validates input and referenced data, computes snapshots/totals, persists the order and items in a single transaction, and returns the created order.

## Proposed contract (example)

- **Method and path:** `POST /sales-orders`
- **Authentication:** Required (Bearer token). `created_by` is taken from the authenticated user.
- **Success:** `201 Created` with the created sales order (including generated `reference_number`, items, totals, and default statuses).
- **Validation errors:** `422 Unprocessable Entity` (missing/invalid fields, empty items, duplicates, invalid references).
- **Not found / invalid references:** `404 Not Found` or `422 Unprocessable Entity` (be consistent with existing API style; diagram shows validation failures leading to `422`/`404` as appropriate).
- **Conflict:** `409 Conflict` (e.g., duplicate constraint issues, if any).
- **Server error:** `500 Internal Server Error` on unexpected failures (transaction rolled back).

### Request body (example)

```json
{
  "student_id": 123,
  "items": [
    {
      "product_id": 10,
      "quantity": 2
    },
    {
      "product_id": 11,
      "quantity": 1
    }
  ]
}
```

Notes:
- `reference_number` is generated server-side (e.g., UUID) and is not sent by the client.
- Item pricing/snapshots (`product_name_snapshot`, `sku_snapshot`, course/gender/size/color snapshots, `unit_price_snapshot`) are resolved server-side from the referenced products (and related data) at creation time.
- `total_amount` is computed server-side as the sum of `quantity * unit_price_snapshot` for all items.
- Default statuses are set by the server/DB (e.g., `payment_status=unpaid`, `fulfillment_status=awaiting_stock`) unless your business rules require otherwise.

## Endpoint flow (Mermaid)

```mermaid
flowchart TD
    A[Client sends POST /sales-orders with Bearer token and JSON body] --> B[Authenticate user]
    B --> C{Authenticated?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Parse and validate request body]
    E --> F{Valid JSON and required fields present?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H{items is non-empty list?}
    H -- No --> G
    H -- Yes --> I[Validate each item: product_id present, quantity is integer > 0]
    I --> J{All item fields valid?}
    J -- No --> G
    J -- Yes --> K{Any duplicate product_id in items?}
    K -- Yes --> L[Return 422 Duplicate product_id in items]
    K -- No --> M[Load student by student_id]
    M --> N{Student exists?}
    N -- No --> O[Return 404 Student not found]
    N -- Yes --> P[Load all referenced products by product_id list]
    P --> Q{All products found and active/valid?}
    Q -- No --> R[Return 422 Invalid or inactive product reference(s)]
    Q -- Yes --> S[Resolve snapshots for each item from product data]
    S --> T[Compute line amounts and total_amount]
    T --> U[Begin database transaction]
    U --> V[Insert sales_orders header]
    V --> W[Generate reference_number and set created_by, totals, default statuses]
    W --> X[Insert sales_order_items rows with snapshots, quantity, amount]
    X --> Y{All inserts succeed?}
    Y -- No --> Z[Rollback transaction]
    Z --> AA{Unique/constraint violation?}
    AA -- Yes --> AB[Return 409 Conflict]
    AA -- No --> AC[Return 500 Internal Server Error]
    Y -- Yes --> AD[Commit transaction]
    AD --> AE[Return 201 Created with sales order and items]
```

## Notes

- Creating a sales order does not record payments or releases by itself; those are handled by separate endpoints (e.g., payments/releases workflows).
- Inventory reservation/deduction behavior (if any) should be defined explicitly (on create, on payment, or on release) and can be added to this flow later.
