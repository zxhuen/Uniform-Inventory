# Deactivate size

**Endpoint:** `DELETE /sizes/delete-size/{size_id}`  
**Authentication:** Required  
**Success:** `200 OK` with `{"detail": "Size deactivated successfully."}`.
Deactivation sets `is_active` to `false`; it does not delete the row. Repeating
the request for an existing inactive size also succeeds.

```mermaid
flowchart TD
    A[Client sends DELETE /sizes/delete-size/size_id with bearer token] --> B[Authenticate user]
    B --> C{Authentication valid?}
    C -- No --> D[Return 401 Unauthorized]
    C -- Yes --> E[Lock and look up size by ID]
    E --> F{Size exists?}
    F -- No --> G[Return 404 Not Found]
    F -- Yes --> H{Already inactive?}
    H -- Yes --> I[Return 200 OK success without another update]
    H -- No --> J[Set is_active to false]
    J --> K[Commit deactivation]
    K --> L{Commit succeeds?}
    L -- No --> M[Rollback; log error and return 500 Internal Server Error]
    L -- Yes --> I
```
