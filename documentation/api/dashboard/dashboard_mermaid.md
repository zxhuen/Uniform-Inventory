
flowchart TD
    A[GET /dashboard/load-dashboard] --> B{Bearer credentials provided?}

    B -- No --> C[Return 401: Missing authentication token]
    B -- Yes --> D[Validate token with Supabase]

    D --> E{Token valid?}
    E -- No --> F[Return 401: Invalid or expired token]
    E -- Yes --> G[Query local User by authenticated user ID]

    G --> H{User found?}
    H -- No --> I[Return 401: User not found]
    H -- Yes --> J[Build dashboard profile response]

    J --> K[Return 200: email, display_name, avatar_url]
