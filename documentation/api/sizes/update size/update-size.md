# Update size

**Endpoint:** `PUT /sizes/edit-size/{size_id}`  
**Authentication:** Required  
**Request body:** At least one supported field; currently only `name`, for
example `{"name": "XL"}`.  
**Success:** `200 OK` with the updated size. Missing or inactive sizes return
`404 Not Found`; duplicate names return `409 Conflict`.

```mermaid
flowchart TD
    A[Client sends PUT /sizes/edit-size/size_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate non-empty update and size name constraints]
    E --> F{Payload valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Lock and look up size by ID]
    H --> I{Size exists and is active?}
    I -- No --> J[Return 404 Not Found]
    I -- Yes --> K[Apply supplied name]
    K --> L[Commit update]
    L --> M{Commit succeeds?}
    M -- No --> N[Rollback; duplicate name returns 409, other database error returns 500]
    M -- Yes --> O[Return 200 OK with updated size]
```
