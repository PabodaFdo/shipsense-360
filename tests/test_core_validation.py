"""Tests for the ShipSense 360 core data quality gate."""

import numpy as np
import pandas as pd
import pytest

from src.etl.transform import transform_core

from src.validation.core_validation import (
    DataQualityError,
    validate_core,
)

from test_transformation import make_payload


@pytest.fixture
def valid_core():
    """Generate a small valid historical source dataset."""

    first = make_payload(
        order_id="1001",
        item_id="5001",
    )

    second = make_payload(
        order_id="1002",
        item_id="5002",
    )

    # Match the observed Standard Class schedule.

    first["Days for shipment (scheduled)"] = "4"
    second["Days for shipment (scheduled)"] = "4"

    return transform_core([
        [first],
        [second],
    ])


def test_valid_core_quality_gate(valid_core):

    report = validate_core(valid_core)

    assert not report["status"].eq("FAIL").any()

    assert report["status"].eq("PASS").any()


@pytest.mark.parametrize(
    "problem, expected_message",
    [
        (
            "duplicate_order",
            "Duplicate order IDs",
        ),
        (
            "duplicate_item",
            "Duplicate item IDs",
        ),
        (
            "orphan_item",
            "Orphan order items",
        ),
        (
            "missing_value",
            "Missing item values",
        ),
        (
            "calendar_mismatch",
            "Calendar-day duration mismatch",
        ),
        (
            "cancellation_mismatch",
            "Cancellation flag mismatch",
        ),
        (
            "product_conflict",
            "Hierarchy: product_id -> product_name",
        ),
    ],
)
def test_blocking_quality_errors(
    valid_core,
    problem,
    expected_message,
):

    orders = valid_core.orders
    items = valid_core.order_items

    if problem == "duplicate_order":

        orders.loc[1, "order_id"] = (
            orders.loc[0, "order_id"]
        )

    elif problem == "duplicate_item":

        items.loc[1, "order_item_id"] = (
            items.loc[0, "order_item_id"]
        )

    elif problem == "orphan_item":

        items.loc[1, "order_id"] = 999999

    elif problem == "missing_value":

        items.loc[0, "product_name"] = pd.NA

    elif problem == "calendar_mismatch":

        orders.loc[
            0, "actual_shipping_calendar_days"
        ] = 9

    elif problem == "cancellation_mismatch":

        orders.loc[
            0, "is_shipping_cancelled"
        ] = True

    elif problem == "product_conflict":

        items.loc[
            1, "product_name"
        ] = "Conflicting product name"

    with pytest.raises(
        DataQualityError,
        match=expected_message,
    ):

        validate_core(valid_core)


def test_financial_warning_preserves_source(valid_core):

    valid_core.order_items.loc[
        0, "recorded_discount_amount"
    ] = 123.45

    original_items = valid_core.order_items.copy()

    report = validate_core(valid_core)

    discount_check = report.loc[
        report["check"].eq(
            "Discount = sales x discount rate"
        )
    ].iloc[0]

    assert discount_check["status"] == "WARN"

    assert discount_check["affected_count"] > 0

    assert not report["status"].eq("FAIL").any()

    pd.testing.assert_frame_equal(
        valid_core.order_items,
        original_items,
        check_exact=True,
    )


def test_full_source_baseline_mismatch(valid_core):

    with pytest.raises(
        DataQualityError,
        match="Initial order count",
    ):

        validate_core(
            valid_core,
            full_source=True,
        )


def test_invalid_core_dtype(valid_core):

    valid_core.order_items["quantity"] = (
        valid_core.order_items["quantity"]
        .astype("int32")
    )

    with pytest.raises(
        DataQualityError,
        match="order_items_core: data types",
    ):

        validate_core(valid_core)


def test_non_finite_financial_value(valid_core):

    valid_core.order_items.loc[
        0, "recorded_line_sales"
    ] = np.inf

    with pytest.raises(
        DataQualityError,
        match="Non-finite financial values",
    ):

        validate_core(valid_core)