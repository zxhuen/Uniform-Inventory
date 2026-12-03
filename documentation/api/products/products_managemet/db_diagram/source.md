
erDiagram
    CATEGORIES ||--o{ PRODUCTS : categorizes
    PRODUCTS ||--o{ PRODUCT_VARIANTS : has
    SIZES o|--o{ PRODUCT_VARIANTS : defines
    PRODUCT_VARIANTS ||--o| INVENTORY : tracks
    PRODUCT_VARIANTS ||--o{ PRODUCT_PRICE_HISTORY : records

    CATEGORIES {
        int id PK
        varchar name UK
        text description
    }

    PRODUCTS {
        int id PK
        int category_id FK
        varchar name
        text description
        text image_url
        boolean is_active
    }

    PRODUCT_VARIANTS {
        int id PK
        int product_id FK
        varchar sku UK
        varchar strand
        varchar gender
        int size_id FK
        decimal unit_price
        boolean is_active
    }

    SIZES {
        int id PK
        varchar name UK
    }

    INVENTORY {
        int id PK
        int product_variant_id FK
        int on_hand_quantity
        int reserved_quantity
        int reorder_level
    }

    PRODUCT_PRICE_HISTORY {
        int id PK
        int product_variant_id FK
        decimal price
        timestamp effective_from
        timestamp effective_until
    }
