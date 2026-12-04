from enum import Enum


class PaymentStatus(str, Enum):
    unpaid = "unpaid"
    paid = "paid"


class FulfillmentStatus(str, Enum):
    pending = "pending"
    awaiting_stock = "awaiting_stock"
    partially_released = "partially_released"
    ready_for_pickup = "ready_for_pickup"
    released = "released"


class StockOrderStatus(str, Enum):
    ordered = "ordered"
    partially_received = "partially_received"
    received = "received"
    cancelled = "cancelled"


class InventoryMovementType(str, Enum):
    stock_in = "stock_in"
    sale = "sale"
    adjustment = "adjustment"
