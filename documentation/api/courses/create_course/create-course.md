# Create course

**Endpoint:** `POST /courses/add-course`  
**Authentication:** Required  
**Request body:** `{"code": "BSCS", "name": "Bachelor of Science in Computer Science"}`  
**Success:** `201 Created` with the created course. A duplicate code returns `409 Conflict`.

flowchart TD
    A[Client sends course code and name] --> B[Validate authenticated user]
    B --> C[Validate request schema]
    C --> D{Course code already exists?}
    D -- Yes --> E[Return 409 Conflict]
    D -- No --> F[Insert active course]
    F --> G[Return 201 Created]
