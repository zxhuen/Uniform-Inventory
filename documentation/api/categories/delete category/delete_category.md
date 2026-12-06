flowchart TD
    A["DELETE /categories/{id}"] --> B["Fetch Category using db.get()"]
    B --> C{"Category Exists?"}

    C -->|No| D["Raise 404 Not Found"]
    C -->|Yes| E{"Category is Active?"}

    E -->|No| F["Return Success Response"]
    E -->|Yes| G["Set is_active = False"]

    G --> H["Commit Transaction"]
    H --> I["Return Success Response"]

    D --> J["Rollback Transaction"]
    F --> K["End"]
    I --> K
    J --> K