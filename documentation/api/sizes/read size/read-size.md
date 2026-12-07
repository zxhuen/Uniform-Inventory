# Read one active size

**Endpoint:** `GET /sizes/get-size/{size_id}`  
**Authentication:** Required  
**Success:** `200 OK` with the size record. Missing or deactivated sizes return
`404 Not Found`.

```mermaid
flowchart TD
    A[Client sends GET /sizes/get-size/size_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Look up size by ID]
    E --> F{Size exists and is active?}
    F -- No --> G[Return 404 Not Found]
    F -- Yes --> H[Return 200 OK with size]
    E -. database query fails .-> I[Log error and return 500 Internal Server Error]
```
