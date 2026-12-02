"""Synthetic regression tests for ShipSense 360 KPI contracts."""

from decimal import Decimal

import pandas as pd
import pytest

from src.eda import kpi_validation as kpi


@pytest.fixture
def logistics_sample():
    """Create controlled order-level classification scenarios."""

    columns = [
        "order_id",
        "fulfillment_outcome_key",
        "delivery_status_source",
        "is_shipping_cancelled",
        "late_delivery_risk_source",
        "actual_shipping_calendar_days",
        "scheduled_shipping_days",
    ]

    records = [
        (1, 1, "Late delivery", False, 1, 4, 2),
        (2, 2, "Advance shipping", False, 0, 1, 3),
        (3, 3, "Shipping on time", False, 0, 2, 2),
        (4, 4, "Shipping canceled", True, 0, 5, 2),
        (5, 0, "Late delivery", True, 1, 4, 2),
        (6, None, "Shipping on time", False, 0, 2, 2),
        (7, 1, None, False, 0, 2, 2),
        (8, 1, "Other outcome", False, 0, 2, 2),
        (9, 1, "Late delivery", False, 0, 4, 2),
        (10, 4, "Shipping canceled", False, 0, 4, 2),
        (11, 1, "Late delivery", False, 1, 1, 2),
        (12, 4, "Shipping canceled", True, 1, 2, 2),
        (13, 2, "Advance shipping", False, 0, 4, 2),
        (14, 3, "Shipping on time", False, 0, 3, 2),
    ]

    frame = pd.DataFrame(
        records,
        columns=columns,
    )

    frame["fulfillment_outcome_key"] = (
        frame["fulfillment_outcome_key"].astype("Int64")
    )

    frame["delivery_status_source"] = (
        frame["delivery_status_source"].astype("string")
    )

    frame["shipping_days_difference"] = (
        frame["actual_shipping_calendar_days"]
        - frame["scheduled_shipping_days"]
    )

    return frame


@pytest.fixture
def commercial_sample():
    """Create two item records belonging to one synthetic order."""

    return pd.DataFrame({
        "order_item_id": [10, 11],
        "order_id": [1, 1],
        "item_count": [1, 1],
        "quantity": [2, 3],
        "recorded_line_sales": [200.0, 150.0],
        "recorded_discount_amount": [20.0, 15.0],
        "recorded_net_amount": [180.0, 135.0],
        "recorded_item_profit": [30.0, -10.0],
    })


def test_classification_precedence(logistics_sample):
    """Verify all classification branches and precedence rules."""

    actual = kpi.classify_logistics_orders(
        logistics_sample
    )

    expected = [
        "ELIGIBLE",
        "ELIGIBLE",
        "ELIGIBLE",
        "CANCELLED",
        "UNKNOWN",
        "UNKNOWN",
        "UNKNOWN",
        "UNKNOWN",
        "CONFLICT",
        "CONFLICT",
        "CONFLICT",
        "CONFLICT",
        "CONFLICT",
        "CONFLICT",
    ]

    assert actual.tolist() == expected


def test_logistics_population_and_metrics(logistics_sample):
    """Verify counts, partitions, duration sums and ratios."""

    metrics = kpi.format_logistics_kpis(
        kpi.calculate_logistics_kpis(logistics_sample)
    )

    assert len(metrics) == 19

    assert metrics["total_orders"] == 14
    assert metrics["eligible_orders"] == 3
    assert metrics["late_orders"] == 1
    assert metrics["on_schedule_orders"] == 1
    assert metrics["early_orders"] == 1

    assert metrics["cancelled_orders"] == 3
    assert metrics["consistent_cancelled_orders"] == 1
    assert metrics["unknown_outcome_orders"] == 4
    assert metrics["conflicting_outcome_orders"] == 6

    assert metrics["total_actual_shipping_days"] == 7
    assert metrics["total_scheduled_shipping_days"] == 7
    assert metrics["total_shipping_days_difference"] == 0

    assert metrics["late_fulfillment_rate_pct"] == (
        Decimal("33.3333")
    )

    assert metrics["cancellation_rate_pct"] == (
        Decimal("21.4286")
    )

    assert metrics["on_schedule_rate_pct"] == (
        Decimal("33.3333")
    )

    assert metrics["early_fulfillment_rate_pct"] == (
        Decimal("33.3333")
    )

    assert metrics["avg_actual_shipping_days"] == (
        Decimal("2.333333")
    )

    assert metrics["avg_scheduled_shipping_days"] == (
        Decimal("2.333333")
    )

    assert metrics["avg_shipping_days_difference"] == (
        Decimal("0.000000")
    )


def test_noneligible_population(logistics_sample):
    """Keep cancellation counts separate from eligibility."""

    selected = logistics_sample.loc[
        logistics_sample["is_shipping_cancelled"]
    ]

    metrics = kpi.calculate_logistics_kpis(
        selected
    )

    assert metrics["total_orders"] == 3
    assert metrics["eligible_orders"] == 0
    assert metrics["cancelled_orders"] == 3

    assert metrics["consistent_cancelled_orders"] == 1
    assert metrics["unknown_outcome_orders"] == 1
    assert metrics["conflicting_outcome_orders"] == 1

    assert metrics["cancellation_rate_pct"] == Decimal("100")

    assert metrics["late_fulfillment_rate_pct"] is None
    assert metrics["on_schedule_rate_pct"] is None
    assert metrics["early_fulfillment_rate_pct"] is None

    for metric in kpi.LOGISTICS_DURATION_MAPPING:
        assert metrics[metric] is None

    for metric in kpi.AVERAGE_COLUMNS:
        assert metrics[metric] is None


def test_empty_logistics_population(logistics_sample):
    """Preserve SQL semantics for zero order records."""

    empty = logistics_sample.iloc[0:0]

    metrics = kpi.calculate_logistics_kpis(empty)

    assert len(metrics) == 19

    for metric in kpi.LOGISTICS_COUNT_MAPPING:
        assert metrics[metric] == 0

    for metric in (
        *kpi.LOGISTICS_DURATION_MAPPING,
        *kpi.RATE_COLUMNS,
        *kpi.AVERAGE_COLUMNS,
    ):
        assert metrics[metric] is None


def test_empty_commercial_population(commercial_sample):
    """Return zero item count and undefined additive measures."""

    empty = commercial_sample.iloc[0:0]

    metrics = kpi.calculate_commercial_kpis(empty)

    assert len(metrics) == 6
    assert metrics["total_order_items"] == 0

    for metric in (
        "total_quantity",
        *kpi.COMMERCIAL_AMOUNT_MAPPING,
    ):
        assert metrics[metric] is None


def test_commercial_recorded_amounts(commercial_sample):
    """Sum recorded item amounts without reconstructing values."""

    metrics = kpi.calculate_commercial_kpis(
        commercial_sample
    )

    assert metrics == {
        "total_order_items": 2,
        "total_quantity": 5,
        "total_recorded_line_sales": 350.0,
        "total_recorded_discount_amount": 35.0,
        "total_recorded_net_amount": 315.0,
        "total_recorded_item_profit": 20.0,
    }


def test_null_safe_component_comparison(logistics_sample):
    """Detect one-sided missingness without rejecting matching NULLs."""

    components = kpi.build_logistics_components(
        logistics_sample
    )

    simulated_sql = components.copy()

    column = "eligible_actual_shipping_days"

    # Replace one valid duration with NULL.
    simulated_sql.loc[0, column] = pd.NA

    # Replace one intentional NULL with zero.
    simulated_sql.loc[3, column] = 0

    comparison = kpi.compare_logistics_components(
        simulated_sql,
        components,
    )

    mismatches = comparison.set_index(
        "component"
    )["mismatch_count"]

    assert mismatches[column] == 2
    assert int(mismatches.sum()) == 2


def test_missing_group_key_retained(logistics_sample):
    """Retain missing grouping values as an observed group."""

    frame = logistics_sample.copy()

    frame["market"] = pd.Series(
        "Europe",
        index=frame.index,
        dtype="string",
    )

    frame.loc[0, "market"] = pd.NA

    components = kpi.build_logistics_components(
        frame
    )

    groups = kpi._build_grouped_python_metrics(
        "logistics",
        frame,
        ("market",),
        logistics_components=components,
    )

    assert set(groups) == {
        ("Europe",),
        (None,),
    }

    assert groups[("Europe",)]["total_orders"] == 13
    assert groups[(None,)]["total_orders"] == 1


def test_postgresql_rounding_precision(logistics_sample):
    """Verify positive and negative decimal midpoint rounding."""

    metrics = kpi.calculate_logistics_kpis(
        logistics_sample
    )

    metrics["late_fulfillment_rate_pct"] = (
        Decimal("0.78125")
    )

    metrics["avg_shipping_days_difference"] = (
        Decimal("-0.0078125")
    )

    formatted = kpi.format_logistics_kpis(
        metrics
    )

    assert formatted["late_fulfillment_rate_pct"] == (
        Decimal("0.7813")
    )

    assert formatted["avg_shipping_days_difference"] == (
        Decimal("-0.007813")
    )


@pytest.mark.parametrize(
    "domain, missing",
    [
        ("logistics", False),
        ("logistics", True),
        ("commercial", False),
        ("commercial", True),
    ],
)
def test_rejects_invalid_analytical_grain(
    logistics_sample,
    commercial_sample,
    domain,
    missing,
):
    """Reject duplicate and missing business identifiers."""

    if domain == "logistics":
        frame = logistics_sample.copy()
        key = "order_id"
        calculate = kpi.calculate_logistics_kpis
    else:
        frame = commercial_sample.copy()
        key = "order_item_id"
        calculate = kpi.calculate_commercial_kpis

    frame[key] = frame[key].astype("Int64")

    if missing:
        frame.loc[0, key] = pd.NA
    else:
        frame.loc[1, key] = frame.loc[0, key]

    with pytest.raises(ValueError, match="unique"):
        calculate(frame)


@pytest.mark.parametrize(
    "case, expected_exception",
    [
        ("missing_flag", ValueError),
        ("incorrect_difference", ValueError),
        ("noninteger_duration", TypeError),
    ],
)
def test_rejects_invalid_logistics_inputs(
    logistics_sample,
    case,
    expected_exception,
):
    """Reject invalid required classification inputs."""

    frame = logistics_sample.copy()

    if case == "missing_flag":

        column = "is_shipping_cancelled"

        frame[column] = frame[column].astype("boolean")
        frame.loc[0, column] = pd.NA

    elif case == "incorrect_difference":

        frame.loc[0, "shipping_days_difference"] = 99

    else:

        column = "actual_shipping_calendar_days"
        frame[column] = frame[column].astype("float64")

    with pytest.raises(expected_exception):
        kpi.calculate_logistics_kpis(frame)


@pytest.mark.parametrize(
    "case, expected_exception",
    [
        ("incorrect_item_count", ValueError),
        ("noninteger_quantity", TypeError),
        ("nonfinite_amount", ValueError),
    ],
)
def test_rejects_invalid_commercial_inputs(
    commercial_sample,
    case,
    expected_exception,
):
    """Reject invalid item components and financial values."""

    frame = commercial_sample.copy()

    if case == "incorrect_item_count":

        frame.loc[0, "item_count"] = 2

    elif case == "noninteger_quantity":

        frame["quantity"] = (
            frame["quantity"].astype("float64")
        )

    else:

        frame.loc[0, "recorded_line_sales"] = float("inf")

    with pytest.raises(expected_exception):
        kpi.calculate_commercial_kpis(frame)


@pytest.mark.parametrize(
    "difference, expected_status",
    [
        ("0.0001", "PASS"),
        ("-0.0001", "PASS"),
        ("0.00010001", "FAIL"),
        ("-0.00010001", "FAIL"),
    ],
)
def test_financial_tolerance_boundaries(
    commercial_sample,
    difference,
    expected_status,
):
    """Validate inclusive absolute tolerance boundaries."""

    python_metrics = kpi.calculate_commercial_kpis(
        commercial_sample
    )

    sql_metrics = python_metrics.copy()

    metric = "total_recorded_line_sales"

    sql_metrics[metric] = (
        Decimal(str(python_metrics[metric]))
        + Decimal(difference)
    )

    comparison = kpi.compare_kpi_metrics(
        "commercial",
        python_metrics,
        sql_metrics,
    )

    statuses = comparison.set_index(
        "metric"
    )["status"]

    assert statuses[metric] == expected_status


def test_null_and_zero_are_not_equivalent(commercial_sample):
    """Accept matching undefined values but reject NULL versus zero."""

    python_metrics = kpi.calculate_commercial_kpis(
        commercial_sample.iloc[0:0]
    )

    sql_metrics = python_metrics.copy()

    matching = kpi.compare_kpi_metrics(
        "commercial",
        python_metrics,
        sql_metrics,
    )

    assert matching["status"].eq("PASS").all()

    sql_metrics["total_quantity"] = 0

    comparison = kpi.compare_kpi_metrics(
        "commercial",
        python_metrics,
        sql_metrics,
    )

    failed = comparison.loc[
        comparison["status"].eq("FAIL"),
        "metric",
    ]

    assert failed.tolist() == ["total_quantity"]


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
    ],
)
def test_rejects_nonfinite_reconciliation_values(
    commercial_sample,
    value,
):
    """Reject invalid numbers instead of treating them as SQL NULL."""

    python_metrics = kpi.calculate_commercial_kpis(
        commercial_sample
    )

    sql_metrics = python_metrics.copy()

    sql_metrics["total_recorded_line_sales"] = value

    with pytest.raises(ValueError, match="finite"):

        kpi.compare_kpi_metrics(
            "commercial",
            python_metrics,
            sql_metrics,
        )