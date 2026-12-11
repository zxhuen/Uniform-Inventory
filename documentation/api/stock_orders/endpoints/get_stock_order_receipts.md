# Get stock-order receipts endpoint

Retrieve every receipt and its received line items for a stock order.

## Contract

- **Method and path:** `GET /stock-orders/{stock_order_id}/receipts`
- **Authentication:** Required; a valid bearer token is required.
- **Success:** `200 OK` with a JSON array of receipt details. Each receipt
  includes its metadata and an `items` array containing the receipt item ID,
  stock-order item ID, received quantity, and creation timestamp.
- **No receipts:** `200 OK` with an empty array when the stock order exists but
  has not been received.
- **Missing order:** `404 Not Found`.
- **Database failure:** `500 Internal Server Error`.

The endpoint includes receipts for inactive stock orders so that their receipt
history remains available for audit.
