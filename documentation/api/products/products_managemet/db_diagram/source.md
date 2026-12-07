
erDiagram
    CATEGORIES ||--o{ PRODUCTS : categorizes
    COURSES o|--o{ PRODUCTS : applies_to
    SIZES o|--o{ PRODUCTS : sized_as

    PRODUCTS ||--o| INVENTORY : has_stock
    PRODUCTS ||--o{ PRODUCT_PRICE_HISTORY : tracks_price
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : has_movements
    PRODUCTS ||--o{ SALES_ORDER_ITEMS : referenced_by
    PRODUCTS ||--o{ STOCK_ORDER_ITEMS : referenced_by

    CATEGORIES {
        int id PK
        string name
        boolean is_active
    }

    COURSES {
        int id PK
        string code
        string name
    }

    SIZES {
        int id PK
        string name
    }

    PRODUCTS {
        int id PK
        int category_id FK
        int course_id FK
        int size_id FK
        string sku
        string name
        decimal unit_price
        boolean is_active
    }

    INVENTORY {
        int id PK
        int product_id FK
        int on_hand_quantity
        int reserved_quantity
        int reorder_level
    }

    PRODUCT_PRICE_HISTORY {
        int id PK
        int product_id FK
        decimal price
    }

    INVENTORY_MOVEMENTS {
        uuid id PK
        int product_id FK
        int quantity
    }

    SALES_ORDER_ITEMS {
        int id PK
        int product_id FK
        int quantity
    }

    STOCK_ORDER_ITEMS {
        int id PK
        int product_id FK
        int ordered_quantity
    }
