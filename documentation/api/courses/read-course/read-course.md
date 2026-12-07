# Read course

**Endpoint:** `GET /courses/get-course/{course_id}`  
**Authentication:** Required  
**Success:** `200 OK` with the active course. Missing or deactivated courses return `404 Not Found`.

```mermaid
flowchart TD
    A[Client requests course ID] --> B[Validate authenticated user]
    B --> C[Look up course]
    C --> D{Course exists and is active?}
    D -- No --> E[Return 404 Not Found]
    D -- Yes --> F[Return course]
```
