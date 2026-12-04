
flowchart TD
    A([Start: add_category]) --> B["Receive name and description"]
    B --> C["Validate using CategorySchema"]

    C --> D{"Validation successful?"}
    D -- No --> E["Raise Validation Error"]
    E --> Z([End])

    D -- Yes --> F["Instantiate Category model"]
    F --> G["db.add(category)"]
    G --> H["await db.commit()"]

    H --> I{"Commit successful?"}

    I -- Yes --> J["await db.refresh(category)"]
    J --> K["Return created category"]
    K --> Z

    I -- No --> L{"IntegrityError?"}

    L -- No --> M["Handle / propagate database error"]
    M --> Z

    L -- Yes --> N["await db.rollback()"]
    N --> O["Inspect SQLSTATE and constraint name"]

    O --> P{"Which constraint failed?"}

    P -- "uq_categories_name" --> Q["Raise CategoryAlreadyExists"]
    P -- "Other constraint" --> R["Raise appropriate domain/database error"]

    Q --> Z
    R --> Z
