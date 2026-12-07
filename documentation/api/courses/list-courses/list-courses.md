# List active courses

**Endpoint:** `GET /courses`  
**Authentication:** Required  
**Response:** `200 OK` with an array of active course records.

```mermaid
flowchart TD
    A[Client sends GET /courses] --> B[Validate authenticated user]
    B --> C[Query active courses]
    C --> D[Return course list]
```
