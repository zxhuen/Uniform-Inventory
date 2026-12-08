# Add stock endpoint

Adds a positive quantity directly to an active product's on-hand inventory.
This operation represents stock physically added now; it does not create or
modify a stock order or stock receipt.

## Contract

- **Method and path:** `POST /inventory/add-stock`
- **Authentication:** Required; record the authenticated user's ID in the
  inventory movement.
- **Success:** `200 OK` with the updated inventory record.
- **Product missing or inactive:** `404 Not Found`.
- **Invalid quantity:** `422 Unprocessable Entity`.
- **Missing inventory row or database failure:** `500 Internal Server Error`;
  roll back all writes.

Request:

```json
{
  "product_id": 123,
  "quantity": 12,
  "notes": "Initial stock received"
}
```

`quantity` must be a positive integer. `notes` is optional. The quantity in
the movement record is positive and its movement type is `stock_in`; the
`stock_receipt_item_id` remains `null` because this request is not a stock
order receipt.

## Flow

```mermaid
flowchart TD
    A[Client sends POST /inventory/add-stock with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate product_id and positive quantity]
    E --> F{Request valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Find product and verify it is active]
    H --> I{Product found and active?}
    I -- No --> J[Return 404 Not Found]
    I -- Yes --> K[Lock the product inventory row]
    K --> L{Inventory row exists?}
    L -- No --> M[Rollback and return 500 Internal Server Error]
    L -- Yes --> N[Increase on_hand_quantity by quantity]
    N --> O[Insert stock_in inventory movement with authenticated user]
    O --> P[Commit both writes in one transaction]
    P --> Q{Commit succeeds?}
    Q -- No --> R[Rollback and return 500 Internal Server Error]
    Q -- Yes --> S[Return 200 OK with updated inventory]
```

Update the inventory row and insert the corresponding inventory movement in
one transaction. If either database write fails, roll back both so the
on-hand balance and movement history cannot diverge.

The success response contains `id`, `product_id`, `on_hand_quantity`,
`reserved_quantity`, `reorder_level`, `created_at`, and `updated_at`.