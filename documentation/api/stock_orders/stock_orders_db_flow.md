```mermaid
erDiagram
    USERS {
        uuid id PK
    }

    PRODUCTS {
        int id PK
    }

    STOCK_ORDERS {
        uuid id PK
        uuid reference_number UK
        uuid created_by FK
        string status
        datetime ordered_at
        datetime updated_at
    }

    STOCK_ORDER_ITEMS {
        int id PK
        uuid stock_order_id FK
        int product_id FK
        int ordered_quantity
        decimal unit_cost
        datetime created_at
    }

    STOCK_RECEIPTS {
        uuid id PK
        uuid stock_order_id FK
        string reference_number UK
        uuid received_by FK
        datetime received_at
        text notes
        datetime created_at
    }

    STOCK_RECEIPT_ITEMS {
        int id PK
        uuid stock_receipt_id FK
        int stock_order_item_id FK
        int received_quantity
        datetime created_at
    }

    INVENTORY {
        int id PK
        int product_id FK, UK
        int on_hand_quantity
    }

    INVENTORY_MOVEMENTS {
        uuid id PK
        int product_id FK
        string movement_type
        int quantity
        int stock_receipt_item_id FK
        uuid created_by FK
        text notes
        datetime created_at
    }

    USERS ||--o{ STOCK_ORDERS : "creates"
    USERS ||--o{ STOCK_RECEIPTS : "receives"
    USERS ||--o{ INVENTORY_MOVEMENTS : "records"
    PRODUCTS ||--o{ STOCK_ORDER_ITEMS : "ordered in"
    STOCK_ORDERS ||--|{ STOCK_ORDER_ITEMS : "contains"
    STOCK_ORDERS ||--o{ STOCK_RECEIPTS : "fulfilled by"
    STOCK_ORDER_ITEMS ||--o{ STOCK_RECEIPT_ITEMS : "received as"
    STOCK_RECEIPTS ||--|{ STOCK_RECEIPT_ITEMS : "contains"
    PRODUCTS ||--o| INVENTORY : "has stock record"
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : "has movement history"
    STOCK_RECEIPT_ITEMS ||--o{ INVENTORY_MOVEMENTS : "creates stock-in movements"
```
