# Deactivate course

**Endpoint:** `DELETE /courses/delete-course/{course_id}`  
**Authentication:** Required  
**Success:** `200 OK` with `{"detail": "Course deactivated successfully."}`. The row is retained; `is_active` is set to `false`.

```mermaid
flowchart TD
    A[Client requests course deletion] --> B[Validate authenticated user]
    B --> C[Find course]
    C --> D{Course exists?}
    D -- No --> E[Return 404 Not Found]
    D -- Yes --> F{Already inactive?}
    F -- Yes --> G[Return success without changing row]
    F -- No --> H[Set is_active to false]
    H --> I[Return success]
```
