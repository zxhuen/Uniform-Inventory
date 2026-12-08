# Product creation endpoint

Creates a product together with its initial inventory, price-history, and
inventory-movement records. All four inserts are committed in one transaction.

## Proposed contract

- **Method and path:** `POST /products/add-product`
- **Authentication:** Required, consistent with the existing API endpoints.
- **Success:** `201 Created` with the created product.
- **Duplicate name within a course:** `409 Conflict`.
- **Invalid payload or references:** `422 Unprocessable Entity`.
- **Database failure:** `500 Internal Server Error`; all inserts are rolled back.

The current model has no product SKU, image URL, or color field. Do not send or
expect those fields in this endpoint.

### Request fields

Required:

- `category_id` — integer ID of an existing active category.
- `name` — string, maximum 150 characters.
- `unit_price` — decimal amount, with up to 10 total digits and 2 decimal
  places as stored by the model.

Optional:

- `course_id` — integer ID of an existing active course, or `null`.
- `size_id` — integer ID of an existing size, or `null`.
- `description` — string or `null`.
- `gender` — string, maximum 20 characters, or `null`.

Example request:

```json
{
  "category_id": 1,
  "course_id": 2,
  "name": "Uniform shirt",
  "description": "Short-sleeve uniform shirt",
  "gender": "Unisex",
  "size_id": 3,
  "unit_price": "25.00"
}
```

The database sets `is_active` to `true` by default and manages `id`,
`created_at`, and `updated_at`. These fields should not be required from the
client.

### Success response

Return the created product with the model's available fields:

```json
{
  "id": 123,
  "category_id": 1,
  "course_id": 2,
  "name": "Uniform shirt",
  "description": "Short-sleeve uniform shirt",
  "gender": "Unisex",
  "size_id": 3,
  "unit_price": "25.00",
  "is_active": true,
  "created_at": "2026-12-07T09:00:00Z",
  "updated_at": "2026-12-07T09:00:00Z"
}
```

## Request flow

```mermaid
flowchart TD
    A[Client sends POST /products/add-product with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E["Validate payload: required category_id, name, unit_price; optional course_id, size_id, description, gender"]
    E --> F{Request valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Verify category_id references an active category]
    H --> I{Category valid?}
    I -- No --> G
    I -- Yes --> J{course_id supplied?}
    J -- Yes --> K[Verify course exists and is active]
    J -- No --> N{size_id supplied?}
    K --> L{Course valid?}
    L -- No --> G
    L -- Yes --> N
    N -- Yes --> O[Verify size exists]
    N -- No --> P[Insert product with is_active true]
    O --> Q{Size valid?}
    Q -- No --> G
    Q -- Yes --> P
    P --> R[Insert inventory row with zero-default quantities]
    R --> S[Insert price history using unit_price and effective_from now]
    S --> T[Insert initial inventory movement]
    T --> U[Commit transaction]
    U --> V[Return 201 Created with product response]
    P -. any database failure .-> W[Rollback all inserts and return 500 Internal Server Error]
    R -. any database failure .-> W
    S -. any database failure .-> W
    T -. any database failure .-> W
```

## Tables involved

- **`products` — required write:** stores the product fields. `category_id` is
  required; `course_id` and `size_id` are optional foreign keys. The
  `(course_id, name)` pair must be unique.
- **`categories` — read for validation:** confirm the category exists and is
  active before insert.
- **`courses` — read for validation when `course_id` is supplied:** confirm
  the course exists and is active.
- **`sizes` — read for validation when `size_id` is supplied:** confirm the
  size exists. The current size model has no active flag.
- **`inventory` — required write:** create one row for every new product.
  `on_hand_quantity`, `reserved_quantity`, and `reorder_level` default to zero.
- **`product_price_history` — required write:** create an initial history row
  using the new product's `unit_price`, with `effective_from` set to the
  creation time and `effective_until` left `null`.
- **`inventory_movements` — required write:** create an initial movement row
  linked to the new product and authenticated user. The model requires a
  movement type and quantity. This proposal assumes an opening `adjustment`
  with quantity `0` to match zero-initialized inventory; if product creation
  accepts an opening stock quantity, record that quantity and use the matching
  movement type instead.

Insert the product, inventory row, initial price history, and initial inventory
movement in one transaction. If any insert fails, roll back all four writes so
the database cannot retain a partially initialized product.

The database enforces uniqueness for `(course_id, name)`. When `course_id` is
`null`, database null semantics allow multiple products with the same name.
