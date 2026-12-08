# List product price history

Returns the historical prices recorded for a product, ordered from oldest to
newest. The current price is included as the open history entry
(`effective_until: null`). Price changes made through product editing close
the previous entry and append a new one.

## Contract

- **Method and path:** `GET /products/{product_id}/price-history`
- **Authentication:** Required; a valid bearer token is required.
- **Success:** `200 OK` with a list of price history records. A valid product
  with no history returns `[]`.
- **Invalid product ID:** `422 Unprocessable Entity` when the ID is not a
  positive integer.
- **Missing product:** `404 Not Found`.
- **Database failure:** `500 Internal Server Error`.

History remains accessible for inactive products because deactivation does not
delete product or price-history records.

Example response:

```json
[
  {
    "id": 41,
    "product_id": 123,
    "price": "25.00",
    "effective_from": "2026-12-07T09:00:00Z",
    "effective_until": "2026-12-08T10:00:00Z",
    "created_at": "2026-12-07T09:00:00Z"
  },
  {
    "id": 42,
    "product_id": 123,
    "price": "27.50",
    "effective_from": "2026-12-08T10:00:00Z",
    "effective_until": null,
    "created_at": "2026-12-08T10:00:00Z"
  }
]
```

## Flow

```mermaid
flowchart TD
    A[Client sends GET /products/product_id/price-history with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate product_id is a positive integer]
    E --> F{Product ID valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Find product, including inactive products]
    H --> I{Product found?}
    I -- No --> J[Return 404 Not Found]
    I -- Yes --> K[Query product_price_history by product_id]
    K --> L[Order entries by effective_from then id]
    L --> M{Database query succeeds?}
    M -- No --> N[Log error and return 500 Internal Server Error]
    M -- Yes --> O[Return 200 OK with price history list]
```