# List active sizes

**Endpoint:** `GET /sizes`  
**Authentication:** Required  
**Success:** `200 OK` with an array of active size records.

```mermaid
flowchart TD
    A[Client sends GET /sizes with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Query active sizes ordered by name and ID]
    E --> F{Database query succeeds?}
    F -- No --> G[Log error and return 500 Internal Server Error]
    F -- Yes --> H[Return 200 OK with size list]
```
