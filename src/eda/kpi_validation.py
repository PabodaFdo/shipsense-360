"""Independent KPI calculations and validation for ShipSense 360 EDA."""

import json

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from math import fsum

import numpy as np
import pandas as pd
from psycopg import Connection

from src.eda.extraction import SHARED_COLUMNS

RECOGNIZED_OUTCOMES = (
    "Late delivery",
    "Advance shipping",
    "Shipping on time",
    "Shipping canceled",
)

LOGISTICS_SOURCE_COLUMNS = (
    "order_id",
    "fulfillment_outcome_key",
    "delivery_status_source",
    "is_shipping_cancelled",
    "late_delivery_risk_source",
    "actual_shipping_calendar_days",
    "scheduled_shipping_days",
    "shipping_days_difference",
)

DURATION_COMPONENTS = {
    "eligible_actual_shipping_days":
        "actual_shipping_calendar_days",
    "eligible_scheduled_shipping_days":
        "scheduled_shipping_days",
    "eligible_shipping_days_difference":
        "shipping_days_difference",
}

LOGISTICS_COUNT_MAPPING = {
    "total_orders": "order_count",
    "eligible_orders": "eligible_order_count",
    "late_orders": "late_order_count",
    "on_schedule_orders": "on_schedule_order_count",
    "early_orders": "early_order_count",
    "cancelled_orders": "cancelled_order_count",
    "consistent_cancelled_orders":
        "consistent_cancelled_order_count",
    "unknown_outcome_orders":
        "unknown_outcome_order_count",
    "conflicting_outcome_orders":
        "conflicting_outcome_order_count",
}

LOGISTICS_DURATION_MAPPING = {
    "total_actual_shipping_days":
        "eligible_actual_shipping_days",
    "total_scheduled_shipping_days":
        "eligible_scheduled_shipping_days",
    "total_shipping_days_difference":
        "eligible_shipping_days_difference",
}

RATE_COLUMNS = (
    "late_fulfillment_rate_pct",
    "cancellation_rate_pct",
    "on_schedule_rate_pct",
    "early_fulfillment_rate_pct",
)

AVERAGE_COLUMNS = (
    "avg_actual_shipping_days",
    "avg_scheduled_shipping_days",
    "avg_shipping_days_difference",
)


def _require_columns(
    frame: pd.DataFrame,
    columns,
) -> None:
    """Reject missing required analytical columns."""

    missing = sorted(
        set(columns).difference(frame.columns)
    )

    if missing:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing)
        )


def _validate_logistics_inputs(
    frame: pd.DataFrame,
) -> None:
    """Validate order grain and required classification inputs."""

    _require_columns(
        frame,
        LOGISTICS_SOURCE_COLUMNS,
    )

    if (
        frame["order_id"].isna().any()
        or not frame["order_id"].is_unique
    ):
        raise ValueError(
            "Logistics calculations require unique, "
            "non-null order identifiers."
        )

    integer_columns = (
        "late_delivery_risk_source",
        "actual_shipping_calendar_days",
        "scheduled_shipping_days",
        "shipping_days_difference",
    )

    required_non_null = (
        "is_shipping_cancelled",
        *integer_columns,
    )

    if frame[list(required_non_null)].isna().any().any():
        raise ValueError(
            "Unexpected NULL classification inputs. "
            "Review the KPI contract before proceeding."
        )

    if not frame.empty:

        if not pd.api.types.is_bool_dtype(
            frame["is_shipping_cancelled"]
        ):
            raise TypeError(
                "The cancellation flag must be Boolean."
            )

        for column in integer_columns:

            if not pd.api.types.is_integer_dtype(
                frame[column]
            ):
                raise TypeError(
                    f"Expected integer input: {column}"
                )

    expected_difference = (
        frame["actual_shipping_calendar_days"]
        - frame["scheduled_shipping_days"]
    )

    if not frame["shipping_days_difference"].eq(
        expected_difference
    ).all():
        raise ValueError(
            "Stored shipping duration differences "
            "do not reconcile."
        )


def classify_logistics_orders(
    frame: pd.DataFrame,
) -> pd.Series:
    """Independently reproduce the KPI eligibility classification."""

    _validate_logistics_inputs(frame)

    outcome = frame["delivery_status_source"]
    outcome_key = frame["fulfillment_outcome_key"]

    cancelled = frame[
        "is_shipping_cancelled"
    ].astype(bool)

    late_indicator = frame[
        "late_delivery_risk_source"
    ]

    difference = frame[
        "shipping_days_difference"
    ]

    is_late = outcome.eq(
        "Late delivery"
    ).fillna(False)

    is_early = outcome.eq(
        "Advance shipping"
    ).fillna(False)

    is_on_schedule = outcome.eq(
        "Shipping on time"
    ).fillna(False)

    is_cancelled_label = outcome.eq(
        "Shipping canceled"
    ).fillna(False)

    # Precedence 1: unknown or reserved outcomes.
    unknown = (
        outcome_key.isna()
        | outcome_key.eq(0).fillna(False)
        | ~outcome.isin(RECOGNIZED_OUTCOMES)
    )

    recognized = ~unknown

    # Precedence 2: inconsistent source flags.
    flag_conflict = (
        cancelled.ne(is_cancelled_label)
        | late_indicator.ne(is_late.astype("int64"))
    )

    consistent = recognized & ~flag_conflict

    # Precedence 3: consistent cancellation.
    consistent_cancelled = (
        consistent & cancelled
    )

    # Precedence 4: validate duration signs.
    duration_matches_outcome = (
        (is_late & difference.gt(0))
        | (is_early & difference.lt(0))
        | (is_on_schedule & difference.eq(0))
    )

    # Precedence 5: remaining consistent outcomes.
    eligible = (
        consistent
        & ~cancelled
        & duration_matches_outcome
    )

    status = pd.Series(
        "UNKNOWN",
        index=frame.index,
        dtype="string",
        name="eligibility_status",
    )

    status.loc[recognized] = "CONFLICT"

    status.loc[
        consistent_cancelled
    ] = "CANCELLED"

    status.loc[eligible] = "ELIGIBLE"

    return status


def build_logistics_components(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Build independent additive KPI components at order grain."""

    status = classify_logistics_orders(frame)

    eligible = status.eq("ELIGIBLE")
    outcome = frame["delivery_status_source"]

    components = pd.DataFrame(
        index=frame.index
    )

    components["eligibility_status"] = status
    components["order_count"] = 1

    components["eligible_order_count"] = (
        eligible.astype("int64")
    )

    components["late_order_count"] = (
        eligible
        & outcome.eq("Late delivery").fillna(False)
    ).astype("int64")

    components["on_schedule_order_count"] = (
        eligible
        & outcome.eq("Shipping on time").fillna(False)
    ).astype("int64")

    components["early_order_count"] = (
        eligible
        & outcome.eq("Advance shipping").fillna(False)
    ).astype("int64")

    # Independent cancellation flag, not exclusive classification.
    components["cancelled_order_count"] = (
        frame["is_shipping_cancelled"].astype("int64")
    )

    components["consistent_cancelled_order_count"] = (
        status.eq("CANCELLED").astype("int64")
    )

    components["unknown_outcome_order_count"] = (
        status.eq("UNKNOWN").astype("int64")
    )

    components["conflicting_outcome_order_count"] = (
        status.eq("CONFLICT").astype("int64")
    )

    # Preserve NULL values for non-eligible durations.
    for target, source in DURATION_COMPONENTS.items():

        components[target] = (
            frame[source]
            .astype("Int64")
            .where(eligible, pd.NA)
        )

    return components


def compare_logistics_components(
    frame: pd.DataFrame,
    components: pd.DataFrame,
) -> pd.DataFrame:
    """Compare independent Python components against SQL columns."""

    _require_columns(
        frame,
        components.columns,
    )

    if not frame.index.equals(components.index):
        raise ValueError(
            "SQL and Python component indexes do not match."
        )

    results = []

    for column in components.columns:

        sql_values = frame[column]
        python_values = components[column]

        both_missing = (
            sql_values.isna()
            & python_values.isna()
        )

        equal_values = (
            sql_values.eq(python_values)
            .fillna(False)
        )

        matches = both_missing | equal_values

        mismatch_count = int(
            (~matches).sum()
        )

        results.append({
            "component": column,
            "rows_compared": len(frame),
            "mismatch_count": mismatch_count,
            "status": (
                "PASS"
                if mismatch_count == 0
                else "FAIL"
            ),
        })

    return pd.DataFrame(results)


def _nullable_integer_sum(
    values: pd.Series,
) -> int | None:
    """Preserve PostgreSQL SUM semantics for empty populations."""

    result = values.sum(min_count=1)

    if pd.isna(result):
        return None

    return int(result)


def _safe_divide(
    numerator: int | None,
    denominator: int,
    multiplier: int = 1,
) -> Decimal | None:
    """Calculate an unrounded ratio with safe NULL behavior."""

    if numerator is None or denominator == 0:
        return None

    return (
        Decimal(numerator)
        * Decimal(multiplier)
        / Decimal(denominator)
    )


def summarize_logistics_components(
    components: pd.DataFrame,
) -> dict:
    """Calculate all 19 logistics measures from additive components."""

    _require_columns(
        components,
        (
            *LOGISTICS_COUNT_MAPPING.values(),
            *LOGISTICS_DURATION_MAPPING.values(),
        ),
    )

    metrics = {}

    for target, source in LOGISTICS_COUNT_MAPPING.items():

        metrics[target] = int(
            components[source].sum()
        )

    for target, source in LOGISTICS_DURATION_MAPPING.items():

        metrics[target] = _nullable_integer_sum(
            components[source]
        )

    total = metrics["total_orders"]
    eligible = metrics["eligible_orders"]

    # Validate exclusive population partition.
    classified_total = (
        eligible
        + metrics["consistent_cancelled_orders"]
        + metrics["unknown_outcome_orders"]
        + metrics["conflicting_outcome_orders"]
    )

    if total != classified_total:
        raise RuntimeError(
            "Logistics population partition failed."
        )

    # Validate eligible outcome partition.
    eligible_outcomes = (
        metrics["late_orders"]
        + metrics["on_schedule_orders"]
        + metrics["early_orders"]
    )

    if eligible != eligible_outcomes:
        raise RuntimeError(
            "Eligible outcome partition failed."
        )

    actual = metrics["total_actual_shipping_days"]
    scheduled = metrics["total_scheduled_shipping_days"]
    difference = metrics["total_shipping_days_difference"]

    if eligible == 0:

        if any(
            value is not None
            for value in (actual, scheduled, difference)
        ):
            raise RuntimeError(
                "Empty eligible population must have NULL sums."
            )

    else:

        if (
            any(
                value is None
                for value in (actual, scheduled, difference)
            )
            or actual - scheduled != difference
        ):
            raise RuntimeError(
                "Eligible duration reconciliation failed."
            )

    metrics["late_fulfillment_rate_pct"] = (
        _safe_divide(
            metrics["late_orders"],
            eligible,
            multiplier=100,
        )
    )

    metrics["cancellation_rate_pct"] = (
        _safe_divide(
            metrics["cancelled_orders"],
            total,
            multiplier=100,
        )
    )

    metrics["on_schedule_rate_pct"] = (
        _safe_divide(
            metrics["on_schedule_orders"],
            eligible,
            multiplier=100,
        )
    )

    metrics["early_fulfillment_rate_pct"] = (
        _safe_divide(
            metrics["early_orders"],
            eligible,
            multiplier=100,
        )
    )

    metrics["avg_actual_shipping_days"] = (
        _safe_divide(actual, eligible)
    )

    metrics["avg_scheduled_shipping_days"] = (
        _safe_divide(scheduled, eligible)
    )

    metrics["avg_shipping_days_difference"] = (
        _safe_divide(difference, eligible)
    )

    return metrics


def calculate_logistics_kpis(
    frame: pd.DataFrame,
) -> dict:
    """Calculate logistics KPIs independently from source inputs."""

    components = build_logistics_components(frame)

    return summarize_logistics_components(
        components
    )


def format_logistics_kpis(
    metrics: dict,
) -> dict:
    """Round output metrics to the PostgreSQL reference precision."""

    formatted = metrics.copy()

    for columns, precision in (
        (RATE_COLUMNS, Decimal("0.0001")),
        (AVERAGE_COLUMNS, Decimal("0.000001")),
    ):

        for column in columns:

            value = formatted[column]

            if value is not None:

                formatted[column] = value.quantize(
                    precision,
                    rounding=ROUND_HALF_UP,
                )

    return formatted

# Commercial KPI contracts


FINANCIAL_ABSOLUTE_TOLERANCE = Decimal("0.0001")

COMMERCIAL_AMOUNT_MAPPING = {
    "total_recorded_line_sales":
        "recorded_line_sales",
    "total_recorded_discount_amount":
        "recorded_discount_amount",
    "total_recorded_net_amount":
        "recorded_net_amount",
    "total_recorded_item_profit":
        "recorded_item_profit",
}

COMMERCIAL_SOURCE_COLUMNS = (
    "order_item_id",
    "order_id",
    "item_count",
    "quantity",
    *COMMERCIAL_AMOUNT_MAPPING.values(),
)

COMMERCIAL_METRIC_NAMES = (
    "total_order_items",
    "total_quantity",
    *COMMERCIAL_AMOUNT_MAPPING.keys(),
)


def _validate_commercial_inputs(
    frame: pd.DataFrame,
) -> None:
    """Validate item grain and required commercial measures."""

    _require_columns(
        frame,
        COMMERCIAL_SOURCE_COLUMNS,
    )

    if (
        frame["order_item_id"].isna().any()
        or not frame["order_item_id"].is_unique
    ):
        raise ValueError(
            "Commercial calculations require unique, "
            "non-null order item identifiers."
        )

    if frame["order_id"].isna().any():
        raise ValueError(
            "Missing commercial parent order identifiers."
        )

    # Empty populations retain their expected column schema.
    if frame.empty:
        return

    required_measures = (
        "item_count",
        "quantity",
        *COMMERCIAL_AMOUNT_MAPPING.values(),
    )

    if frame[list(required_measures)].isna().any().any():
        raise ValueError(
            "Unexpected NULL commercial measures."
        )

    for column in ("item_count", "quantity"):

        if not pd.api.types.is_integer_dtype(
            frame[column]
        ):
            raise TypeError(
                f"Expected integer measure: {column}"
            )

    if not frame["item_count"].eq(1).all():
        raise ValueError(
            "Each commercial record must represent one item."
        )

    for column in COMMERCIAL_AMOUNT_MAPPING.values():

        values = frame[column]

        if not (
            pd.api.types.is_float_dtype(values)
            or pd.api.types.is_integer_dtype(values)
        ):
            raise TypeError(
                f"Expected numeric financial measure: {column}"
            )

        if not np.isfinite(
            values.to_numpy(dtype="float64")
        ).all():
            raise ValueError(
                f"Non-finite financial measure: {column}"
            )


def calculate_commercial_kpis(
    frame: pd.DataFrame,
) -> dict:
    """Calculate all six commercial KPIs at item grain."""

    _validate_commercial_inputs(frame)

    # Preserve SQL empty-population semantics.
    metrics = {
        "total_order_items": len(frame),
        "total_quantity": None,
    }

    for metric in COMMERCIAL_AMOUNT_MAPPING:
        metrics[metric] = None

    if frame.empty:
        return metrics

    # Quantity is additive at item grain.
    metrics["total_quantity"] = int(
        frame["quantity"].sum(min_count=1)
    )

    # Sum recorded amounts without reconstructing financial values.
    for target, source in COMMERCIAL_AMOUNT_MAPPING.items():

        metrics[target] = fsum(
            frame[source].to_numpy(dtype="float64")
        )

    return metrics

# Live SQL-Python KPI reconciliation


LOGISTICS_METRIC_NAMES = (
    *LOGISTICS_COUNT_MAPPING.keys(),
    *LOGISTICS_DURATION_MAPPING.keys(),
    *RATE_COLUMNS,
    *AVERAGE_COLUMNS,
)

LOGISTICS_OVERALL_VIEW = (
    "mart.vw_logistics_kpi_overall"
)

COMMERCIAL_OVERALL_VIEW = (
    "mart.vw_commercial_kpi_overall"
)


def _read_overall_metrics(
    connection: Connection,
    view_name: str,
    metric_names: tuple[str, ...],
) -> dict:
    """Read one aggregate row from an internal trusted SQL view."""

    selected_columns = ",\n    ".join(metric_names)

    query = (
        f"SELECT\n    {selected_columns}\n"
        f"FROM {view_name};"
    )

    with connection.cursor() as cursor:

        cursor.execute(query)

        if cursor.description is None:
            raise RuntimeError(
                "SQL reference query returned no metadata."
            )

        actual_columns = tuple(
            column.name
            for column in cursor.description
        )

        if actual_columns != metric_names:
            raise RuntimeError(
                "Unexpected SQL reference columns."
            )

        row = cursor.fetchone()

        if row is None:
            raise RuntimeError(
                "SQL reference view returned no summary row."
            )

        if cursor.fetchone() is not None:
            raise RuntimeError(
                "Overall SQL reference must return exactly one row."
            )

    return dict(
        zip(metric_names, row, strict=True)
    )


def fetch_overall_sql_kpis(
    connection: Connection,
) -> tuple[dict, dict]:
    """Read both overall KPI references from the active transaction."""

    logistics_metrics = _read_overall_metrics(
        connection,
        LOGISTICS_OVERALL_VIEW,
        LOGISTICS_METRIC_NAMES,
    )

    commercial_metrics = _read_overall_metrics(
        connection,
        COMMERCIAL_OVERALL_VIEW,
        COMMERCIAL_METRIC_NAMES,
    )

    return logistics_metrics, commercial_metrics


def _as_decimal(value) -> Decimal:
    """Convert a finite numeric metric without unnecessary float parsing."""

    result = Decimal(str(value))

    if not result.is_finite():
        raise ValueError(
            "Reconciliation requires finite numeric values."
        )

    return result


def compare_kpi_metrics(
    domain: str,
    python_metrics: dict,
    sql_metrics: dict,
) -> pd.DataFrame:
    """Compare KPI results using domain-specific precision rules."""

    if domain == "logistics":

        expected_metrics = LOGISTICS_METRIC_NAMES

    elif domain == "commercial":

        expected_metrics = COMMERCIAL_METRIC_NAMES

    else:

        raise ValueError(
            f"Unsupported KPI domain: {domain}"
        )

    if set(python_metrics) != set(expected_metrics):
        raise ValueError(
            "Unexpected Python metric configuration."
        )

    if set(sql_metrics) != set(expected_metrics):
        raise ValueError(
            "Unexpected SQL metric configuration."
        )

    results = []

    for metric in expected_metrics:

        python_value = python_metrics[metric]
        sql_value = sql_metrics[metric]

        tolerance = (
            FINANCIAL_ABSOLUTE_TOLERANCE
            if metric in COMMERCIAL_AMOUNT_MAPPING
            else Decimal("0")
        )

        # None represents a genuinely undefined KPI.
        # Non-finite numerical values are rejected separately.
        python_decimal = (
            None
            if python_value is None
            else _as_decimal(python_value)
        )

        sql_decimal = (
            None
            if sql_value is None
            else _as_decimal(sql_value)
        )

        if python_decimal is None or sql_decimal is None:

            absolute_difference = None

            passed = (
                python_decimal is None
                and sql_decimal is None
            )

        else:

            absolute_difference = abs(
                python_decimal - sql_decimal
            )

            passed = (
                absolute_difference <= tolerance
            )

        results.append({
            "domain": domain,
            "metric": metric,
            "sql_value": (
                None
                if sql_decimal is None
                else str(sql_decimal)
            ),
            "python_value": (
                None
                if python_decimal is None
                else str(python_decimal)
            ),
            "absolute_difference": (
                None
                if absolute_difference is None
                else str(absolute_difference)
            ),
            "tolerance": str(tolerance),
            "status": "PASS" if passed else "FAIL",
        })

    return pd.DataFrame(results)

# Grouped KPI reconciliation contracts


LOGISTICS_GROUPS = {
    "shipping_mode": (
        "shipping_mode_key",
        "shipping_mode",
    ),
    "monthly": (
        "order_month_start",
    ),
    "market": (
        "market",
    ),
    "region": (
        "market",
        "order_region",
    ),
    "customer_segment": (
        "customer_segment_key",
        "customer_segment",
    ),
    "region_mode": (
        "market",
        "order_region",
        "shipping_mode_key",
        "shipping_mode",
    ),
}

COMMERCIAL_GROUPS = {
    "monthly": (
        "order_month_start",
    ),
    "product": (
        "product_key",
        "product_id",
        "product_name",
        "category_id",
        "category_name",
        "department_id",
        "department_name",
    ),
    "category": (
        "category_id",
        "category_name",
    ),
    "department": (
        "department_id",
        "department_name",
    ),
    "customer_segment": (
        "customer_segment_key",
        "customer_segment",
    ),
    "market": (
        "market",
    ),
    "region": (
        "market",
        "order_region",
    ),
    "shipping_mode": (
        "shipping_mode_key",
        "shipping_mode",
    ),
}

GROUPED_KPI_CONTRACTS = {
    "logistics": (
        LOGISTICS_GROUPS,
        LOGISTICS_METRIC_NAMES,
    ),
    "commercial": (
        COMMERCIAL_GROUPS,
        COMMERCIAL_METRIC_NAMES,
    ),
}


def _normalize_group_value(value):
    """Normalize equivalent SQL and pandas grouping values."""

    if pd.isna(value):
        return None

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.date()

    if isinstance(value, np.generic):
        return value.item()

    return value


def _normalize_group_key(
    values: tuple,
) -> tuple:
    """Create a consistent, hashable grouping key."""

    return tuple(
        _normalize_group_value(value)
        for value in values
    )

def _read_grouped_sql_metrics(
    connection: Connection,
    view_name: str,
    group_columns: tuple[str, ...],
    metric_names: tuple[str, ...],
) -> dict:
    """Read grouped reference metrics from a trusted SQL view."""

    expected_columns = (
        *group_columns,
        *metric_names,
    )

    selected_columns = ", ".join(expected_columns)

    query = (
        f"SELECT {selected_columns} "
        f"FROM {view_name};"
    )

    results = {}

    with connection.cursor() as cursor:

        cursor.execute(query)

        if cursor.description is None:
            raise RuntimeError(
                "Grouped SQL query returned no metadata."
            )

        actual_columns = tuple(
            column.name
            for column in cursor.description
        )

        if actual_columns != expected_columns:
            raise RuntimeError(
                f"Unexpected columns in {view_name}."
            )

        group_size = len(group_columns)

        for row in cursor.fetchall():

            key = _normalize_group_key(
                row[:group_size]
            )

            if key in results:
                raise RuntimeError(
                    f"Duplicate SQL group in {view_name}."
                )

            results[key] = dict(
                zip(
                    metric_names,
                    row[group_size:],
                    strict=True,
                )
            )

    return results


def fetch_grouped_sql_kpis(
    connection: Connection,
) -> dict:
    """Fetch all 14 grouped KPI views from one active transaction."""

    references = {}

    for domain, contract in GROUPED_KPI_CONTRACTS.items():

        group_definitions, metric_names = contract

        for suffix, group_columns in group_definitions.items():

            view_name = (
                f"mart.vw_{domain}_kpi_{suffix}"
            )

            references[view_name] = (
                _read_grouped_sql_metrics(
                    connection,
                    view_name,
                    group_columns,
                    metric_names,
                )
            )

    return references

def _build_grouped_python_metrics(
    domain: str,
    frame: pd.DataFrame,
    group_columns: tuple[str, ...],
    logistics_components: pd.DataFrame | None = None,
) -> dict:
    """Calculate independent metrics for every observed group."""

    _require_columns(
        frame,
        group_columns,
    )

    if domain not in ("logistics", "commercial"):
        raise ValueError(
            f"Unsupported KPI domain: {domain}"
        )

    if domain == "logistics":

        if logistics_components is None:
            raise ValueError(
                "Independent logistics components are required."
            )

        if not frame.index.equals(
            logistics_components.index
        ):
            raise ValueError(
                "Logistics component alignment failed."
            )

    grouping = (
        group_columns[0]
        if len(group_columns) == 1
        else list(group_columns)
    )

    grouped = frame.groupby(
        grouping,
        dropna=False,
        observed=True,
        sort=False,
    )

    results = {}
    grouped_row_count = 0

    for raw_key, positions in grouped.indices.items():

        key_values = (
            (raw_key,)
            if len(group_columns) == 1
            else raw_key
        )

        key = _normalize_group_key(key_values)

        if key in results:
            raise RuntimeError(
                "Duplicate normalized Python group."
            )

        grouped_row_count += len(positions)

        if domain == "logistics":

            metrics = summarize_logistics_components(
                logistics_components.iloc[positions]
            )

            metrics = format_logistics_kpis(
                metrics
            )

        else:

            metrics = calculate_commercial_kpis(
                frame.iloc[positions]
            )

        results[key] = metrics

    if grouped_row_count != len(frame):
        raise RuntimeError(
            "Grouped population does not cover all input rows."
        )

    return results


def reconcile_grouped_kpis(
    logistics_df: pd.DataFrame,
    commercial_df: pd.DataFrame,
    sql_references: dict,
) -> pd.DataFrame:
    """Reconcile every grouped SQL reference against Python."""

    expected_views = {
        f"mart.vw_{domain}_kpi_{suffix}"
        for domain, contract in GROUPED_KPI_CONTRACTS.items()
        for suffix in contract[0]
    }

    if set(sql_references) != expected_views:
        raise ValueError(
            "Unexpected grouped SQL reference inventory."
        )

    # Validate global analytical populations before grouping.
    logistics_components = build_logistics_components(
        logistics_df
    )

    _validate_commercial_inputs(commercial_df)

    results = []

    for domain, contract in GROUPED_KPI_CONTRACTS.items():

        group_definitions, _ = contract

        frame = (
            logistics_df
            if domain == "logistics"
            else commercial_df
        )

        for suffix, group_columns in group_definitions.items():

            view_name = (
                f"mart.vw_{domain}_kpi_{suffix}"
            )

            sql_groups = sql_references[view_name]

            python_groups = _build_grouped_python_metrics(
                domain,
                frame,
                group_columns,
                logistics_components=(
                    logistics_components
                    if domain == "logistics"
                    else None
                ),
            )

            sql_keys = set(sql_groups)
            python_keys = set(python_groups)

            missing_groups = sql_keys - python_keys
            unexpected_groups = python_keys - sql_keys

            if missing_groups or unexpected_groups:
                raise RuntimeError(
                    f"Group coverage failed for {view_name}: "
                    f"missing={len(missing_groups)}, "
                    f"unexpected={len(unexpected_groups)}"
                )

            for key, sql_metrics in sql_groups.items():

                comparison = compare_kpi_metrics(
                    domain,
                    python_groups[key],
                    sql_metrics,
                )

                comparison["view"] = view_name

                comparison["group_key"] = json.dumps(
                    key,
                    ensure_ascii=False,
                    default=str,
                )

                results.append(comparison)

    if not results:
        return pd.DataFrame(
            columns=[
                "domain",
                "metric",
                "sql_value",
                "python_value",
                "absolute_difference",
                "tolerance",
                "status",
                "view",
                "group_key",
            ]
        )

    return pd.concat(
        results,
        ignore_index=True,
    )

# Cross-mart shared attribute validation


def compare_shared_dimensions(
    logistics_df: pd.DataFrame,
    commercial_df: pd.DataFrame,
) -> pd.DataFrame:
    """Validate shared attributes against each item's parent order."""

    _validate_logistics_inputs(logistics_df)
    _validate_commercial_inputs(commercial_df)

    _require_columns(logistics_df, SHARED_COLUMNS)
    _require_columns(commercial_df, SHARED_COLUMNS)

    parent_orders = (
        logistics_df[
            ["order_id", *SHARED_COLUMNS]
        ]
        .set_index("order_id")
    )

    item_parent_ids = commercial_df["order_id"]

    orphan_count = int(
        (~item_parent_ids.isin(parent_orders.index)).sum()
    )

    orders_without_items = int(
        (
            ~parent_orders.index.isin(
                item_parent_ids.unique()
            )
        ).sum()
    )

    if orphan_count or orders_without_items:
        raise RuntimeError(
            "Cross-mart parent-order coverage failed: "
            f"orphans={orphan_count}, "
            f"orders_without_items={orders_without_items}"
        )

    date_columns = {
        "order_date",
        "shipping_date",
        "order_month_start",
        "shipping_month_start",
    }

    results = []

    for column in SHARED_COLUMNS:

        parent_values = item_parent_ids.map(
            parent_orders[column]
        )

        item_values = commercial_df[column]

        # Normalize date representations before comparison.
        if column in date_columns:

            parent_values = pd.to_datetime(
                parent_values,
                errors="raise",
            )

            item_values = pd.to_datetime(
                item_values,
                errors="raise",
            )

        both_missing = (
            parent_values.isna()
            & item_values.isna()
        )

        equal_values = (
            parent_values.eq(item_values)
            .fillna(False)
        )

        matches = both_missing | equal_values

        mismatch_count = int(
            (~matches).sum()
        )

        results.append({
            "attribute": column,
            "items_compared": len(commercial_df),
            "mismatch_count": mismatch_count,
            "status": (
                "PASS"
                if mismatch_count == 0
                else "FAIL"
            ),
        })

    return pd.DataFrame(results)

# Representative filter scenarios


FILTER_SCENARIOS = {
    "S01_all_history": (
        "TRUE",
        (),
    ),
    "S02_order_month_2017_09": (
        "order_month_start = %s",
        (date(2017, 9, 1),),
    ),
    "S03_shipping_month_2018_02": (
        "shipping_month_start = %s",
        (date(2018, 2, 1),),
    ),
    "S04_europe_standard_2017": (
        """
        market = %s
        AND shipping_mode = %s
        AND order_year = %s
        """,
        ("Europe", "Standard Class", 2017),
    ),
    "S05_cancelled_orders": (
        "is_shipping_cancelled IS TRUE",
        (),
    ),
    "S06_unknown_outcomes": (
        "eligibility_status = %s",
        ("UNKNOWN",),
    ),
    "S07_empty_population": (
        "FALSE",
        (),
    ),
}


def _read_filter_summary(
    connection: Connection,
    query: str,
    parameters: tuple,
    metric_names: tuple[str, ...],
) -> dict:
    """Read and validate one filtered SQL aggregate row."""

    with connection.cursor() as cursor:

        cursor.execute(query, parameters)

        if cursor.description is None:
            raise RuntimeError(
                "Filtered query returned no column metadata."
            )

        actual_columns = tuple(
            column.name
            for column in cursor.description
        )

        if actual_columns != metric_names:
            raise RuntimeError(
                "Unexpected filtered SQL metric columns."
            )

        row = cursor.fetchone()

        if row is None:
            raise RuntimeError(
                "Filtered query returned no aggregate row."
            )

        if cursor.fetchone() is not None:
            raise RuntimeError(
                "Expected exactly one filtered aggregate row."
            )

    return dict(
        zip(metric_names, row, strict=True)
    )


def fetch_filter_sql_kpis(
    connection: Connection,
) -> dict:
    """Fetch SQL references for all representative filter scenarios."""

    count_expressions = [
        f"COALESCE(SUM({source}), 0) AS {target}"
        for target, source in LOGISTICS_COUNT_MAPPING.items()
    ]

    duration_expressions = [
        f"SUM({source}) AS {target}"
        for target, source in LOGISTICS_DURATION_MAPPING.items()
    ]

    logistics_expressions = ",\n".join(
        count_expressions + duration_expressions
    )

    commercial_expressions = ",\n".join(
        [
            "COALESCE(SUM(item_count), 0) AS total_order_items",
            "SUM(quantity) AS total_quantity",
            *[
                f"SUM({source}) AS {target}"
                for target, source
                in COMMERCIAL_AMOUNT_MAPPING.items()
            ],
        ]
    )

    references = {}

    for scenario, contract in FILTER_SCENARIOS.items():

        predicate, parameters = contract

        logistics_query = f"""
            WITH components AS (
                SELECT
                    {logistics_expressions}
                FROM mart.vw_logistics_order_base
                WHERE {predicate}
            )
            SELECT
                components.*,
                round(
                    100.0 * late_orders
                    / NULLIF(eligible_orders, 0), 4
                ) AS late_fulfillment_rate_pct,
                round(
                    100.0 * cancelled_orders
                    / NULLIF(total_orders, 0), 4
                ) AS cancellation_rate_pct,
                round(
                    100.0 * on_schedule_orders
                    / NULLIF(eligible_orders, 0), 4
                ) AS on_schedule_rate_pct,
                round(
                    100.0 * early_orders
                    / NULLIF(eligible_orders, 0), 4
                ) AS early_fulfillment_rate_pct,
                round(
                    total_actual_shipping_days::numeric
                    / NULLIF(eligible_orders, 0), 6
                ) AS avg_actual_shipping_days,
                round(
                    total_scheduled_shipping_days::numeric
                    / NULLIF(eligible_orders, 0), 6
                ) AS avg_scheduled_shipping_days,
                round(
                    total_shipping_days_difference::numeric
                    / NULLIF(eligible_orders, 0), 6
                ) AS avg_shipping_days_difference
            FROM components;
        """

        commercial_query = f"""
            WITH selected_orders AS (
                SELECT order_id
                FROM mart.vw_logistics_order_base
                WHERE {predicate}
            )
            SELECT
                {commercial_expressions}
            FROM mart.vw_commercial_item_base AS item
            WHERE EXISTS (
                SELECT 1
                FROM selected_orders AS selected
                WHERE selected.order_id = item.order_id
            );
        """

        references[scenario] = {
            "logistics": _read_filter_summary(
                connection,
                logistics_query,
                parameters,
                LOGISTICS_METRIC_NAMES,
            ),
            "commercial": _read_filter_summary(
                connection,
                commercial_query,
                parameters,
                COMMERCIAL_METRIC_NAMES,
            ),
        }

    return references

def build_filter_masks(
    logistics_df: pd.DataFrame,
    components: pd.DataFrame,
) -> dict:
    """Create independent Python masks for the filter scenarios."""

    _require_columns(
        logistics_df,
        (
            "order_month_start",
            "shipping_month_start",
            "market",
            "shipping_mode",
            "order_year",
            "is_shipping_cancelled",
        ),
    )

    if not logistics_df.index.equals(components.index):
        raise ValueError(
            "Filter component alignment failed."
        )

    order_month = pd.to_datetime(
        logistics_df["order_month_start"],
        errors="raise",
    )

    shipping_month = pd.to_datetime(
        logistics_df["shipping_month_start"],
        errors="raise",
    )

    masks = {
        "S01_all_history": pd.Series(
            True,
            index=logistics_df.index,
        ),
        "S02_order_month_2017_09": order_month.eq(
            pd.Timestamp("2017-09-01")
        ),
        "S03_shipping_month_2018_02": shipping_month.eq(
            pd.Timestamp("2018-02-01")
        ),
        "S04_europe_standard_2017": (
            logistics_df["market"].eq("Europe")
            & logistics_df["shipping_mode"].eq("Standard Class")
            & logistics_df["order_year"].eq(2017)
        ),
        "S05_cancelled_orders": (
            logistics_df["is_shipping_cancelled"].eq(True)
        ),
        "S06_unknown_outcomes": (
            components["eligibility_status"].eq("UNKNOWN")
        ),
        "S07_empty_population": pd.Series(
            False,
            index=logistics_df.index,
        ),
    }

    return {
        name: mask.fillna(False).astype(bool)
        for name, mask in masks.items()
    }


def reconcile_filter_scenarios(
    logistics_df: pd.DataFrame,
    commercial_df: pd.DataFrame,
    sql_references: dict,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reconcile filtered populations and their KPI measures."""

    if set(sql_references) != set(FILTER_SCENARIOS):
        raise ValueError(
            "Unexpected filter scenario inventory."
        )

    components = build_logistics_components(
        logistics_df
    )

    _validate_commercial_inputs(commercial_df)

    masks = build_filter_masks(
        logistics_df,
        components,
    )

    if set(masks) != set(FILTER_SCENARIOS):
        raise RuntimeError(
            "Python filter scenario inventory is incomplete."
        )

    results = []
    population_summary = []

    for scenario, mask in masks.items():

        selected_order_ids = logistics_df.loc[
            mask, "order_id"
        ]

        filtered_components = components.loc[mask]

        # Propagate the selected order population to item grain.
        commercial_mask = commercial_df[
            "order_id"
        ].isin(selected_order_ids)

        filtered_commercial = commercial_df.loc[
            commercial_mask
        ]

        python_logistics = format_logistics_kpis(
            summarize_logistics_components(
                filtered_components
            )
        )

        python_commercial = calculate_commercial_kpis(
            filtered_commercial
        )

        # Each selected order must retain its item population.
        distinct_parent_orders = (
            filtered_commercial["order_id"].nunique()
        )

        if distinct_parent_orders != len(selected_order_ids):
            raise RuntimeError(
                f"Filtered parent coverage failed: {scenario}"
            )

        population_summary.append({
            "scenario": scenario,
            "orders": python_logistics["total_orders"],
            "eligible_orders": python_logistics["eligible_orders"],
            "late_orders": python_logistics["late_orders"],
            "items": python_commercial["total_order_items"],
            "quantity": python_commercial["total_quantity"],
            "late_rate_pct": (
                python_logistics["late_fulfillment_rate_pct"]
            ),
            "cancellation_rate_pct": (
                python_logistics["cancellation_rate_pct"]
            ),
        })

        for domain, metrics in (
            ("logistics", python_logistics),
            ("commercial", python_commercial),
        ):

            comparison = compare_kpi_metrics(
                domain,
                metrics,
                sql_references[scenario][domain],
            )

            comparison["scenario"] = scenario

            results.append(comparison)

    return (
        pd.concat(results, ignore_index=True),
        pd.DataFrame(population_summary),
    )