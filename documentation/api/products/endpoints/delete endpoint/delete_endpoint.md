# Delete product endpoint

Soft-deactivates a product by setting its `is_active` field to `false`. The
product and its related inventory and history records are retained.

## Contract

- **Method and path:** `DELETE /products/delete-product/{product_id}`
- **Authentication:** Required; a valid bearer token is required.
- **Success:** `200 OK` with `{"detail": "Product deactivated successfully."}`
- **Missing product:** `404 Not Found`.
- **Database failure:** `500 Internal Server Error`.

Deleting an already inactive product is idempotent and returns the same
successful response. Deactivated products are omitted from `GET /products`
but remain visible in `GET /products/list-all` with `is_active: false`.

## Flow

```mermaid
flowchart TD
    A[Client sends DELETE /products/delete-product/product_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Find product and lock row for update]
    E --> F{Product found?}
    F -- No --> G[Return 404 Not Found]
    F -- Yes --> H{Product already inactive?}
    H -- Yes --> J[Return 200 OK success message]
    H -- No --> I[Set is_active to false]
    I --> K[Commit transaction]
    K --> L{Commit succeeds?}
    L -- No --> M[Rollback and return 500 Internal Server Error]
    L -- Yes --> J
```