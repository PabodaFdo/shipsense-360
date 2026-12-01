"""Tests for reusable ShipSense 360 core transformations."""

import pandas as pd
import pytest

from config.source_columns import APPROVED_SOURCE_COLUMNS

from src.etl.transform import (
    ITEM_CORE_COLUMNS,
    ORDER_CORE_COLUMNS,
    ReferenceReconciliationError,
    TransformationError,
    reconcile_core_references,
    transform_core,
)


def make_payload(
    order_id="1001",
    item_id="5001",
):
    """Create a valid synthetic DataCo source record."""

    payload = {
        "Order Id": order_id,
        "Order Customer Id": "101",
        "Days for shipping (real)": "5",
        "Days for shipment (scheduled)": "3",
        "Shipping Mode": " Standard Class ",
        "Delivery Status": " Late delivery ",
        "Late_delivery_risk": "1",
        "Order Status": " COMPLETE ",
        "Customer Segment": " Consumer ",
        "Market": " LATAM ",
        "Order Region": " South America ",
        "Order Country": " Brazil ",
        "Order State": " Sao Paulo ",
        "Order City": " Sao Paulo ",
        "order date (DateOrders)": "1/10/2017 10:30",
        "shipping date (DateOrders)": "1/15/2017 10:30",
        "Order Item Id": item_id,
        "Product Card Id": "10",
        "Category Id": "13",
        "Department Id": "5",
        "Product Name": " Café Product ",
        "Category Name": " Electronics ",
        "Department Name": " Technology ",
        "Order Item Quantity": "2",
        "Order Item Product Price": "149.9900",
        "Sales": "299.98",
        "Order Item Discount": "20.00",
        "Order Item Discount Rate": "0.066671",
        "Order Item Total": "279.98",
        "Order Profit Per Order": "-10.50",
        "Order Item Profit Ratio": "-0.0375",
    }

    assert set(payload) == set(
        APPROVED_SOURCE_COLUMNS
    )

    return payload


def test_valid_core_transformation():

    first = make_payload(
        order_id="1001",
        item_id="5001",
    )

    second = make_payload(
        order_id="1001",
        item_id="5002",
    )

    third = make_payload(
        order_id="1002",
        item_id="5003",
    )

    third["Delivery Status"] = "Shipping canceled"
    third["Late_delivery_risk"] = "0"

    # The same order appears in separate chunks.
    core = transform_core([
        [first],
        [second, third],
    ])

    assert core.source_row_count == 3

    assert core.orders.shape == (2, 18)
    assert core.order_items.shape == (3, 16)

    assert list(core.orders.columns) == list(
        ORDER_CORE_COLUMNS
    )

    assert list(core.order_items.columns) == list(
        ITEM_CORE_COLUMNS
    )

    assert core.orders["order_id"].tolist() == [
        1001, 1002
    ]

    assert core.order_items["order_item_id"].tolist() == [
        5001, 5002, 5003
    ]

    assert core.orders["shipping_mode"].tolist() == [
        "Standard Class",
        "Standard Class",
    ]

    assert core.orders["shipping_days_difference"].tolist() == [
        2, 2
    ]

    assert core.orders["is_shipping_cancelled"].tolist() == [
        False, True
    ]

    assert core.orders["late_delivery_risk_source"].tolist() == [
        1, 0
    ]

    assert core.order_items["product_name"].tolist() == [
        " Café Product ",
        " Café Product ",
        " Café Product ",
    ]

    assert core.order_items["category_name"].tolist() == [
        "Electronics",
        "Electronics",
        "Electronics",
    ]

    assert core.order_items["recorded_item_profit"].tolist() == [
        -10.50, -10.50, -10.50
    ]

    assert core.order_items["recorded_line_sales"].tolist() == [
        299.98, 299.98, 299.98
    ]

    assert core.orders.loc[
        0, "order_datetime"
    ] == pd.Timestamp("2017-01-10 10:30")

    assert str(
        core.orders["order_datetime"].dtype
    ) == "datetime64[us]"

    assert str(
        core.orders["is_shipping_cancelled"].dtype
    ) == "bool[pyarrow]"

    assert str(
        core.order_items["recorded_line_sales"].dtype
    ) == "float64"


@pytest.mark.parametrize(
    "field, conflicting_value",
    [
        ("Shipping Mode", "First Class"),
        (
            "shipping date (DateOrders)",
            "1/16/2017 10:30",
        ),
    ],
)
def test_conflicting_order_attributes(
    field,
    conflicting_value,
):

    first = make_payload(item_id="5001")
    second = make_payload(item_id="5002")

    second[field] = conflicting_value

    with pytest.raises(
        TransformationError,
        match="Conflicting order-level",
    ):

        transform_core([
            [first],
            [second],
        ])


def test_duplicate_item_identifiers():

    first = make_payload(item_id="5001")
    second = make_payload(item_id="5001")

    with pytest.raises(
        TransformationError,
        match="Duplicate order-item",
    ):

        transform_core([
            [first],
            [second],
        ])


def test_invalid_timestamp():

    payload = make_payload()

    payload["order date (DateOrders)"] = "invalid-date"

    with pytest.raises(
        TransformationError,
        match="Invalid timestamps",
    ):

        transform_core([[payload]])


@pytest.mark.parametrize(
    "invalid_value",
    ["inf", "-inf"],
)
def test_non_finite_financial_values(invalid_value):

    payload = make_payload()

    payload["Sales"] = invalid_value

    with pytest.raises(
        TransformationError,
        match="Non-finite financial",
    ):

        transform_core([[payload]])


def test_missing_source_values():

    payload = make_payload()

    payload["Shipping Mode"] = ""

    with pytest.raises(
        TransformationError,
        match="Missing core source values",
    ):

        transform_core([[payload]])


def test_reference_reconciliation(tmp_path):

    core = transform_core([
        [make_payload()],
    ])

    core.orders.to_parquet(
        tmp_path / "orders_core.parquet",
        engine="pyarrow",
        index=False,
    )

    core.order_items.to_parquet(
        tmp_path / "order_items_core.parquet",
        engine="pyarrow",
        index=False,
    )

    reconcile_core_references(
        core,
        reference_dir=tmp_path,
    )


def test_reference_mismatch_rejected(tmp_path):

    core = transform_core([
        [make_payload()],
    ])

    core.orders.to_parquet(
        tmp_path / "orders_core.parquet",
        engine="pyarrow",
        index=False,
    )

    changed_items = core.order_items.copy()

    changed_items.loc[
        0, "recorded_line_sales"
    ] += 0.001

    changed_items.to_parquet(
        tmp_path / "order_items_core.parquet",
        engine="pyarrow",
        index=False,
    )

    with pytest.raises(
        ReferenceReconciliationError,
        match="recorded_line_sales",
    ):

        reconcile_core_references(
            core,
            reference_dir=tmp_path,
        )