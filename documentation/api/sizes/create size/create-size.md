# Create size

**Endpoint:** `POST /sizes/add-size`  
**Authentication:** Required  
**Request body:** `{"name": "M"}`  
**Success:** `201 Created` with the created size. Existing names return
`409 Conflict`; invalid names return `422 Unprocessable Entity`.

```mermaid
flowchart TD
    A[Client sends POST /sizes/add-size with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Validate name: non-blank and at most 10 characters]
    E --> F{Payload valid?}
    F -- No --> G[Return 422 Unprocessable Entity]
    F -- Yes --> H[Look for existing size name]
    H --> I{Name already exists?}
    I -- Yes --> J[Return 409 Conflict]
    I -- No --> K[Insert size]
    K --> L{Insert succeeds?}
    L -- No --> M[Rollback; duplicate returns 409, other database error returns 500]
    L -- Yes --> N[Return 201 Created with size]
```
