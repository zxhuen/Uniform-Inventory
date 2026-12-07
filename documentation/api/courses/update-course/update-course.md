# Update course

**Endpoint:** `PUT /courses/edit-course/{course_id}`  
**Authentication:** Required  
**Request body:** At least one of `code` or `name`.  
**Success:** `200 OK` with the updated course. Duplicate codes return `409 Conflict`.

```mermaid
flowchart TD
    A[Client sends course ID and changed fields] --> B[Validate authenticated user]
    B --> C[Validate request schema]
    C --> D[Find active course]
    D --> E{Course found?}
    E -- No --> F[Return 404 Not Found]
    E -- Yes --> G{New code already exists?}
    G -- Yes --> H[Return 409 Conflict]
    G -- No --> I[Update provided fields]
    I --> J[Return updated course]
```
