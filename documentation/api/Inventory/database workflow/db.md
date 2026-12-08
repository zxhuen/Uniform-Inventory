```mermaid
erDiagram
    PRODUCTS {
        int id PK
        boolean is_active
    }

    USERS {
        uuid id PK
    }

    INVENTORY {
        int id PK
        int product_id FK, UK
        int on_hand_quantity
        int reserved_quantity
        int reorder_level
        datetime updated_at
    }

    INVENTORY_MOVEMENTS {
        uuid id PK
        int product_id FK
        string movement_type
        int quantity
        uuid created_by FK
        text notes
        datetime created_at
    }

    PRODUCTS ||--|| INVENTORY : "has stock record"
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : "has movement history"
    USERS ||--o{ INVENTORY_MOVEMENTS : "records stock-in"
```

For a direct stock-in, read the active product and authenticated user, lock
and update `inventory.on_hand_quantity`, and insert an `inventory_movements`
record with `movement_type` set to `stock_in`. Commit the inventory update and
movement insert in one transaction.