# Proposed product creation endpoint

> **Proposal only:** the product creation endpoint is not implemented yet. This
> document describes a possible flow based on the current SQLAlchemy models.

## Proposed contract

- **Method and path:** `POST /products/add-product`
- **Authentication:** Required, consistent with the existing API endpoints.
- **Success:** `201 Created` with the created product.
- **Conflict:** `409 Conflict` if the SKU is already in use.
- **Invalid references or payload:** `422 Unprocessable Entity`.
- **Unexpected database failure:** `500 Internal Server Error`.

The request should include the required product fields: `sku`, `name`,
`category_id`, and `unit_price`. Optional fields include `description`,
`image_url`, `gender`, `course_id`, `size_id`, and `color`. The response should
include the generated `id`, all product fields, `is_active`, `created_at`, and
`updated_at`.

## Proposed flow

```mermaid
flowchart TD
    A[Client sends POST /products/add-product with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate required fields and field limits]
    E --> F{Request valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Check SKU uniqueness]
    H --> I{SKU already exists?}
    I -- Yes --> J[Return 409 Conflict]
    I -- No --> K[Verify category_id exists and category is active]
    K --> L{Category valid?}
    L -- No --> M[Return 422 Unprocessable Entity]
    L -- Yes --> N{course_id supplied?}
    N -- Yes --> O[Verify course exists and is active]
    N -- No --> Q{size_id supplied?}
    O --> P{Course valid?}
    P -- No --> M
    P -- Yes --> Q
    Q -- Yes --> R[Verify size exists]
    Q -- No --> S[Insert product row]
    R --> T{Size valid?}
    T -- No --> M
    T -- Yes --> S
    S --> U{Optional inventory initialization requested?}
    U -- No --> V[Commit transaction]
    U -- Yes --> W[Insert inventory row with supplied values or zero defaults]
    W --> V
    V --> X[Return 201 Created with product response]
    V -. database failure .-> Y[Rollback and return 500 Internal Server Error]
```

## Tables involved

- **`products` — written:** stores the new product. Its `sku` is unique;
  `category_id` is required; `course_id` and `size_id` are optional.
- **`categories` — read for validation:** the referenced category should exist
  and be active.
- **`courses` — read for validation when `course_id` is supplied:** the
  referenced course should exist and be active.
- **`sizes` — read for validation when `size_id` is supplied:** the referenced
  size should exist. The current size model has no active flag.
- **`inventory` — optional write:** create a row only if product creation is
  intended to initialize inventory. The current relationship allows a product
  to exist without an inventory row, and inventory quantities default to zero.

Keep the product insert and any optional inventory insert in one database
transaction so that a failure does not leave a partially created product.
`product_price_history` and `inventory_movements` are not required for a basic
product insert; add writes to them only if the endpoint is explicitly designed
to record initial price history or stock movements.
