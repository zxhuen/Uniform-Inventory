
flowchart TD
    A["Product Management"] --> B["Select Category"]

    B --> C["Books"]
    B --> D["Uniforms"]
    B --> E["School Supplies"]
    B --> F["Other Categories"]

    C --> G["View Products"]
    D --> G
    E --> G
    F --> G

    G --> H["Create / Select Product"]

    H --> I["Product Information"]
    I --> J["Name"]
    I --> K["Description"]
    I --> L["Image"]
    I --> M["Category"]

    H --> N["Manage Product Variants"]

    N --> O["Create Variant"]
    O --> P["SKU"]
    O --> Q["Strand (Optional)"]
    O --> R["Gender (Optional)"]
    O --> S["Size (Optional)"]
    O --> T["Unit Price"]

    N --> U["View / Update Variants"]
