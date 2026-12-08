# Product edit endpoint

## Contract

- **Method and path:** `PUT /products/edit-product/{product_id}`
- **Authentication:** Required.
- **Success:** `200 OK` with the updated product.
- **Missing or inactive product:** `404 Not Found`.
- **Duplicate name within a course:** `409 Conflict`.
- **Invalid payload or references:** `422 Unprocessable Entity`.
- **Database failure:** `500 Internal Server Error`; all changes are rolled
  back.

## Request fields

Require at least one editable field. Omitted fields keep their current values.

- `category_id` — optional positive integer; if supplied, must reference an
  existing active category.
- `course_id` — optional positive integer or `null`; if an ID is supplied, it
  must reference an existing active course. `null` removes the course link.
- `name` — optional non-blank string, maximum 150 characters.
- `description` — optional string or `null`; `null` clears the description.
- `gender` — optional non-blank string, maximum 20 characters, or `null` to
  clear it.
- `size_id` — optional positive integer or `null`; if an ID is supplied, it
  must reference an existing size. `null` removes the size link.
- `unit_price` — optional non-negative decimal with up to 10 total digits and
  2 decimal places.

The request must not include removed fields (`sku`, `color`, or `image_url`),
`id`, `is_active`, or timestamps. Product deactivation should remain a separate
operation.

Example request:

```json
{
  "name": "Updated uniform shirt",
  "description": null,
  "unit_price": "27.50"
}
```

## Success response

Return the updated product using the same response shape as product creation:

```json
{
  "id": 123,
  "category_id": 1,
  "course_id": 2,
  "name": "Updated uniform shirt",
  "description": null,
  "gender": "Unisex",
  "size_id": 3,
  "unit_price": "27.50",
  "is_active": true,
  "created_at": "2026-12-07T09:00:00Z",
  "updated_at": "2026-12-07T10:00:00Z"
}
```

## Flow

```mermaid
flowchart TD
    A[Client sends PUT /products/edit-product/product_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate editable fields and require at least one]
    E --> F{Request valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Find active product and lock row for update]
    H --> I{Product found?}
    I -- No --> J[Return 404 Not Found]
    I -- Yes --> K{category_id supplied?}
    K -- Yes --> L[Verify category exists and is active]
    K -- No --> N{course_id supplied?}
    L --> M{Category valid?}
    M -- No --> G
    M -- Yes --> N
    N -- Yes --> O[Verify course exists and is active]
    N -- No --> Q{size_id supplied?}
    O --> P{Course valid?}
    P -- No --> G
    P -- Yes --> Q
    Q -- Yes --> R[Verify size exists]
    Q -- No --> T[Apply supplied product field changes]
    R --> S{Size valid?}
    S -- No --> G
    S -- Yes --> T
    T --> U{unit_price changed?}
    U -- No --> X[Commit product update]
    U -- Yes --> V[Close current price history at effective time]
    V --> W[Insert new price history using new unit_price]
    W --> X
    X --> Y[Return 200 OK with updated product]
    T -. database failure .-> Z[Rollback all changes and return 500 Internal Server Error]
    V -. database failure .-> Z
    W -. database failure .-> Z
    X -. database failure .-> Z
```

## Related table effects

- **`products` — update:** change only supplied fields and let `updated_at`
  update automatically.
- **`categories` — read only when `category_id` is supplied:** reject missing
  or inactive category references.
- **`courses` — read only when `course_id` is supplied and non-null:** reject
  missing or inactive course references.
- **`sizes` — read only when `size_id` is supplied and non-null:** reject a
  missing size.
- **`product_price_history` — conditional write:** only when `unit_price`
  actually changes, set the current open record's `effective_until` to the
  update time and insert a new row with the new price and `effective_from`
  set to that same time. If the current open history record is unexpectedly
  missing, fail and roll back rather than silently create an incomplete
  history.
- **`inventory` — no write:** a product edit does not alter stock quantities.
- **`inventory_movements` — no write:** no stock movement occurred.
- **`sales_order_items` and `stock_order_items` — no write:** historical order
  details should remain unchanged.

Lock the product row and commit the product and any price-history changes in a
single transaction. The database enforces uniqueness for `(course_id, name)`;
editing a product to a name already used by another product in the same course
returns `409 Conflict`. When `course_id` is `null`, database null semantics
allow multiple products with the same name.