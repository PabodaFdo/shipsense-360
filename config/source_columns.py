"""Approved DataCo source fields for ShipSense 360 ingestion."""

SOURCE_ENCODING = "latin1"

EXPECTED_SOURCE_COLUMN_COUNT = 53

EXPECTED_SOURCE_ROW_COUNT = 180_519

DEFAULT_CSV_CHUNK_SIZE = 10_000


# Order-level attributes required by orders_core.

ORDER_SOURCE_COLUMNS = (
    "Order Id",
    "Order Customer Id",
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Shipping Mode",
    "Delivery Status",
    "Late_delivery_risk",
    "Order Status",
    "Customer Segment",
    "Market",
    "Order Region",
    "Order Country",
    "Order State",
    "Order City",
    "order date (DateOrders)",
    "shipping date (DateOrders)",
)


# Item-level attributes required by order_items_core.

ITEM_SOURCE_COLUMNS = (
    "Order Item Id",
    "Order Id",
    "Product Card Id",
    "Category Id",
    "Department Id",
    "Product Name",
    "Category Name",
    "Department Name",
    "Order Item Quantity",
    "Order Item Product Price",
    "Sales",
    "Order Item Discount",
    "Order Item Discount Rate",
    "Order Item Total",
    "Order Profit Per Order",
    "Order Item Profit Ratio",
)


# Combine the required columns while preserving order
# and removing duplicate field names.

APPROVED_SOURCE_COLUMNS = tuple(
    dict.fromkeys(
        ORDER_SOURCE_COLUMNS + ITEM_SOURCE_COLUMNS
    )
)