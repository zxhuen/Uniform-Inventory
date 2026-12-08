# Filter inventory by category

Returns inventory balances with their product details. Optionally filter by
category using the `category_id` query parameter. Only active products in
active categories are listed.

## Contract

- **Method and path:** `GET /inventory`
- **Authentication:** Required; a valid bearer token is required.
- **Optional filter:** `category_id` — positive integer category ID.
- **Success:** `200 OK` with a list of product and inventory records. No matches
  returns `[]`.
- **Invalid category ID value:** `422 Unprocessable Entity` when the supplied
  ID is not a positive integer.
- **Database failure:** `500 Internal Server Error`.

An ID that is a valid positive integer but has no matching active category
returns an empty list. Results are ordered by product name, then product ID.

Example request:

```http
GET /inventory?category_id=3
```

Example response:

```json
[
  {
    "product": {
      "id": 123,
      "category_id": 3,
      "course_id": null,
      "name": "Uniform shirt",
      "description": null,
      "gender": "Unisex",
      "size_id": 2,
      "unit_price": "25.00",
      "is_active": true,
      "created_at": "2026-12-07T09:00:00Z",
      "updated_at": "2026-12-07T09:00:00Z"
    },
    "inventory": {
      "id": 20,
      "product_id": 123,
      "on_hand_quantity": 12,
      "reserved_quantity": 0,
      "reorder_level": 0,
      "created_at": "2026-12-07T09:00:00Z",
      "updated_at": "2026-12-08T10:00:00Z"
    }
  }
]
```

## Flow

```mermaid
flowchart TD
    A[Client sends GET /inventory with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate optional category_id]
    E --> F{category_id valid positive integer?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Query inventory joined to products and categories]
    H --> I{category_id supplied?}
    I -- Yes --> J[Filter by category_id]
    I -- No --> K[Keep all categories]
    J --> L[Keep active products in active categories]
    K --> L
    L --> M[Order by product name and id]
    M --> N{Database query succeeds?}
    N -- No --> O[Log error and return 500 Internal Server Error]
    N -- Yes --> P[Return 200 OK with product and inventory list]
```

The endpoint only reads `products`, `categories`, and `inventory`; it does not
change stock quantities or insert inventory movements.