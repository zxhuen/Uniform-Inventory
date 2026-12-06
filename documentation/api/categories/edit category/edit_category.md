flowchart TD
    A["PUT /categories/edit-category/{id}"] --> B["Authentication: Fetch User"]
    B --> C["SQLAlchemy Autobegins Transaction"]
    C --> D["Fetch Category by ID using db.get()"]
    D --> E{"Category Exists?"}

    E -->|No| F["Raise 404 Not Found"]
    E -->|Yes| G["Update Provided Fields"]
    G --> H["Commit Transaction"]
    H --> I["Return Updated Category"]

    F --> J["Rollback Transaction"]
    I --> K["End"]
    J --> K