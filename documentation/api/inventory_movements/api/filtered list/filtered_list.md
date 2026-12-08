# Filtered inventory movements

Lists inventory movement history, optionally filtered by product, product
category, and/or movement type. Filters can be combined. Historical movements
are retained in the response even if the related product or category is now
inactive.

## Contract

- **Method and path:** `GET /inventory-movements`
- **Authentication:** Required; a valid bearer token is required.
- **Optional filters:**
  - `product_id` — positive product ID.
  - `category_id` — positive category ID belonging to the product.
  - `movement_type` — `stock_in`, `sale`, or `adjustment`.
- **Success:** `200 OK` with matching movement records; no matches returns
  `[]`.
- **Invalid filter value:** `422 Unprocessable Entity`.
- **Database failure:** `500 Internal Server Error`.

Results are ordered newest first by `created_at`, with movement ID as a
tie-breaker. Each movement includes the full product response details,
including its category/course/size IDs, gender, description, price, active
status, and timestamps.

Example:

```http
GET /inventory-movements?category_id=3&movement_type=stock_in
```

```json
[
  {
    "id": "8b0af1e4-e595-4b4c-9ab1-07ab02c8cd76",
    "product_id": 123,
    "movement_type": "stock_in",
    "quantity": 12,
    "stock_receipt_item_id": null,
    "sales_order_item_id": null,
    "created_by": "fe8c63d4-f0c9-4504-9226-16012c480ea8",
    "notes": "Initial stock received",
    "created_at": "2026-12-08T10:00:00Z",
    "product": {
      "id": 123,
      "category_id": 3,
      "course_id": 2,
      "name": "Uniform shirt",
      "description": "Short-sleeve uniform shirt",
      "gender": "Unisex",
      "size_id": 2,
      "unit_price": "25.00",
      "is_active": true,
      "created_at": "2026-12-07T09:00:00Z",
      "updated_at": "2026-12-07T09:00:00Z"
    }
  }
]
```

## Flow

```mermaid
flowchart TD
    A[Client sends GET /inventory-movements with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate optional product_id, category_id, movement_type]
    E --> F{All supplied filters valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Query inventory movements joined to products and categories]
    H --> I{product_id supplied?}
    I -- Yes --> J[Filter by product_id]
    I -- No --> K[Skip product filter]
    J --> L{category_id supplied?}
    K --> L
    L -- Yes --> M[Filter by product category_id]
    L -- No --> N[Skip category filter]
    M --> O{movement_type supplied?}
    N --> O
    O -- Yes --> P[Filter by movement_type]
    O -- No --> Q[Skip movement type filter]
    P --> R[Order newest first]
    Q --> R
    R --> S{Database query succeeds?}
    S -- No --> T[Log error and return 500 Internal Server Error]
    S -- Yes --> U[Return 200 OK with movements and product details]
```

This is a read-only endpoint. It does not update inventory balances or create
movement records.