"""Automated core data quality validation for ShipSense 360."""

import math

import numpy as np
import pandas as pd

from config.etl_config import PROJECT_ROOT, PROCESSED_DIR

from config.source_columns import (
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
)

from src.etl.batch_manager import create_batch

from src.etl.transform import (
    CoreDatasets,
    ORDER_CORE_COLUMNS,
    ITEM_CORE_COLUMNS,
    ORDER_COLUMN_MAPPING,
    ITEM_COLUMN_MAPPING,
    DATE_COLUMN_MAPPING,
    SOURCE_DTYPES,
    reconcile_core_references,
    transform_staged_batch,
)

from src.ingestion.extract import inspect_source
from src.ingestion.staging_loader import load_staging
from src.warehouse.connection import get_connection


COMMERCIAL_TOLERANCE = 0.01
AGGREGATE_TOLERANCE = 0.0001

REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "etl"
    / "core_validation.csv"
)


EXPECTED_TOTALS = {
    "recorded_line_sales": 36784735.0133798420,
    "recorded_discount_amount": 3730378.4025925691,
    "recorded_net_amount": 33054402.3802166134,
    "recorded_item_profit": 3966902.9740503570,
}


EXPECTED_OUTCOMES = {
    "Late delivery": 36_048,
    "Advance shipping": 15_127,
    "Shipping on time": 11_722,
    "Shipping canceled": 2_855,
}


EXPECTED_SHIPPING_MODES = {
    "Standard Class": 39_324,
    "Second Class": 12_778,
    "First Class": 10_079,
    "Same Day": 3_571,
}


SCHEDULED_DAYS_BY_MODE = {
    "Standard Class": 4,
    "Second Class": 2,
    "First Class": 1,
    "Same Day": 0,
}


FINANCIAL_COLUMNS = (
    "recorded_unit_price",
    "recorded_line_sales",
    "recorded_discount_amount",
    "recorded_net_amount",
    "recorded_item_profit",
    "reported_discount_rate",
    "reported_profit_ratio",
)


DESTINATION_COLUMNS = (
    "market",
    "order_region",
    "order_country",
    "order_state",
    "order_city",
)


ORDER_EXPECTED_DTYPES = {
    target: SOURCE_DTYPES[source]
    for source, target in ORDER_COLUMN_MAPPING.items()
}

ORDER_EXPECTED_DTYPES.update({
    target: "datetime64[us]"
    for target in DATE_COLUMN_MAPPING.values()
})

ORDER_EXPECTED_DTYPES.update({
    "is_shipping_cancelled": "bool[pyarrow]",
    "shipping_days_difference": "int64",
})


ITEM_EXPECTED_DTYPES = {
    target: SOURCE_DTYPES[source]
    for source, target in ITEM_COLUMN_MAPPING.items()
}


class DataQualityError(RuntimeError):
    """Raised when blocking data quality checks fail."""


class QualityReport:
    """Collect aggregate validation results without raw records."""

    def __init__(self):

        self.results = []

    def add(
        self,
        check,
        affected_count,
        unit,
        severity="FAIL",
        detail="",
    ):

        affected_count = int(affected_count)

        self.results.append({
            "check": check,
            "status": (
                "PASS"
                if affected_count == 0
                else severity
            ),
            "affected_count": affected_count,
            "unit": unit,
            "detail": detail,
        })

    def ensure_passed(self):
        """Stop processing when blocking checks have failed."""

        failures = [
            result["check"]
            for result in self.results
            if result["status"] == "FAIL"
        ]

        if failures:
            raise DataQualityError(
                "Blocking validation failures: "
                + "; ".join(failures)
            )

    def to_frame(self):

        return pd.DataFrame(self.results)


def validate_schema(
    frame,
    expected_columns,
    expected_dtypes,
    table_name,
    report,
):
    """Validate core column names, order and data types."""

    report.add(
        f"{table_name}: schema",
        int(list(frame.columns) != list(expected_columns)),
        "schemas",
    )

    report.ensure_passed()

    mismatched_types = [
        column
        for column, expected_type in expected_dtypes.items()
        if str(frame[column].dtype) != expected_type
    ]

    report.add(
        f"{table_name}: data types",
        len(mismatched_types),
        "columns",
        detail=", ".join(mismatched_types),
    )

    report.ensure_passed()


def validate_structure(core, report):
    """Validate schema, missingness, grain and identifiers."""

    orders = core.orders
    items = core.order_items

    validate_schema(
        orders,
        ORDER_CORE_COLUMNS,
        ORDER_EXPECTED_DTYPES,
        "orders_core",
        report,
    )

    validate_schema(
        items,
        ITEM_CORE_COLUMNS,
        ITEM_EXPECTED_DTYPES,
        "order_items_core",
        report,
    )

    report.add(
        "Empty core datasets",
        int(orders.empty) + int(items.empty),
        "datasets",
    )

    report.add(
        "Missing order values",
        orders.isna().sum().sum(),
        "values",
    )

    report.add(
        "Missing item values",
        items.isna().sum().sum(),
        "values",
    )

    report.ensure_passed()

    report.add(
        "Duplicate order IDs",
        orders["order_id"].duplicated().sum(),
        "orders",
    )

    report.add(
        "Duplicate item IDs",
        items["order_item_id"].duplicated().sum(),
        "items",
    )

    report.add(
        "Orphan order items",
        (~items["order_id"].isin(orders["order_id"])).sum(),
        "items",
    )

    report.add(
        "Orders without items",
        (~orders["order_id"].isin(items["order_id"])).sum(),
        "orders",
    )

    report.add(
        "Source-to-core item count mismatch",
        abs(core.source_row_count - len(items)),
        "items",
    )

    report.ensure_passed()


def validate_shipping(orders, report):
    """Validate the observed DataCo shipping business rules."""

    actual = orders["actual_shipping_calendar_days"]
    scheduled = orders["scheduled_shipping_days"]

    difference = orders["shipping_days_difference"]

    order_datetime = orders["order_datetime"]
    shipping_datetime = orders["shipping_datetime"]

    delivery_status = orders["delivery_status_source"]

    cancelled = orders["is_shipping_cancelled"]

    late_risk = orders["late_delivery_risk_source"]

    report.add(
        "Negative actual shipping days",
        actual.lt(0).sum(),
        "orders",
    )

    report.add(
        "Negative scheduled shipping days",
        scheduled.lt(0).sum(),
        "orders",
    )

    report.add(
        "Shipping before order placement",
        shipping_datetime.lt(order_datetime).sum(),
        "orders",
    )

    calendar_days = (
        shipping_datetime.dt.normalize()
        - order_datetime.dt.normalize()
    ).dt.days

    report.add(
        "Calendar-day duration mismatch",
        calendar_days.ne(actual).sum(),
        "orders",
    )

    report.add(
        "Shipping difference mismatch",
        difference.ne(actual - scheduled).sum(),
        "orders",
    )

    report.add(
        "Unrecognized fulfilment outcome",
        (~delivery_status.isin(EXPECTED_OUTCOMES)).sum(),
        "orders",
    )

    report.add(
        "Invalid late-risk labels",
        (~late_risk.isin([0, 1])).sum(),
        "orders",
    )

    report.add(
        "Cancellation flag mismatch",
        cancelled.ne(
            delivery_status.eq("Shipping canceled")
        ).sum(),
        "orders",
    )

    expected_late_risk = (
        delivery_status.eq("Late delivery")
        .astype("int64")
    )

    report.add(
        "Source late-risk mismatch",
        late_risk.ne(expected_late_risk).sum(),
        "orders",
    )

    # Do not infer cancellation from the duration difference.

    invalid_outcome = (
        (
            delivery_status.eq("Late delivery")
            & difference.le(0)
        )
        | (
            delivery_status.eq("Advance shipping")
            & difference.ge(0)
        )
        | (
            delivery_status.eq("Shipping on time")
            & difference.ne(0)
        )
    )

    report.add(
        "Fulfilment duration inconsistency",
        invalid_outcome.sum(),
        "orders",
    )

    expected_scheduled = orders["shipping_mode"].map(
        SCHEDULED_DAYS_BY_MODE
    )

    report.add(
        "Shipping mode schedule mismatch",
        (
            expected_scheduled.isna()
            | expected_scheduled.ne(scheduled)
        ).sum(),
        "orders",
    )

    elapsed_days = (
        shipping_datetime - order_datetime
    ).dt.total_seconds() / 86400

    report.add(
        "Elapsed-day differences",
        elapsed_days.ne(actual).sum(),
        "orders",
        severity="INFO",
        detail=(
            "Actual shipping duration uses calendar days, "
            "not elapsed 24-hour periods."
        ),
    )

    report.ensure_passed()


def validate_product_hierarchy(items, report):
    """Validate business-key consistency in product attributes."""

    relationships = (
        ("product_id", "product_name"),
        ("product_id", "category_id"),
        ("product_id", "department_id"),
        ("category_id", "category_name"),
        ("category_id", "department_id"),
        ("department_id", "department_name"),
    )

    for identifier, attribute in relationships:

        values_per_identifier = (
            items.groupby(identifier)[attribute]
            .nunique(dropna=False)
        )

        report.add(
            f"Hierarchy: {identifier} -> {attribute}",
            values_per_identifier.gt(1).sum(),
            "identifiers",
        )

    report.ensure_passed()


def validate_financial_values(items, report):
    """Reject non-finite values and report commercial discrepancies."""

    financial_values = items[
        list(FINANCIAL_COLUMNS)
    ].to_numpy(dtype="float64")

    report.add(
        "Non-finite financial values",
        (~np.isfinite(financial_values)).sum(),
        "values",
    )

    report.add(
        "Non-positive item quantity",
        items["quantity"].le(0).sum(),
        "items",
    )

    report.ensure_passed()

    checks = (
        (
            "Sales = quantity x price",
            items["recorded_line_sales"],
            items["quantity"] * items["recorded_unit_price"],
        ),
        (
            "Discount = sales x discount rate",
            items["recorded_discount_amount"],
            (
                items["recorded_line_sales"]
                * items["reported_discount_rate"]
            ),
        ),
        (
            "Net amount = sales - discount",
            items["recorded_net_amount"],
            (
                items["recorded_line_sales"]
                - items["recorded_discount_amount"]
            ),
        ),
        (
            "Profit = net amount x profit ratio",
            items["recorded_item_profit"],
            (
                items["recorded_net_amount"]
                * items["reported_profit_ratio"]
            ),
        ),
    )

    for check, recorded, calculated in checks:

        outside_tolerance = ~np.isclose(
            recorded,
            calculated,
            atol=COMMERCIAL_TOLERANCE,
            rtol=0,
        )

        report.add(
            check,
            outside_tolerance.sum(),
            "items",
            severity="WARN",
            detail=(
                "Absolute screening tolerance: 0.01; "
                "recorded values retained."
            ),
        )

    report.add(
        "Negative recorded item profits",
        items["recorded_item_profit"].lt(0).sum(),
        "items",
        severity="INFO",
        detail="Valid source values retained.",
    )

    report.add(
        "Negative reported profit ratios",
        items["reported_profit_ratio"].lt(0).sum(),
        "items",
        severity="INFO",
        detail="Valid source values retained.",
    )


def validate_initial_baselines(core, report):
    """Reconcile the complete initial DataCo dataset."""

    orders = core.orders
    items = core.order_items

    count_checks = (
        ("Initial order count", len(orders), 65_752),
        ("Initial item count", len(items), 180_519),
        ("Initial quantity total", int(items["quantity"].sum()), 384_079),
        ("Distinct products", items["product_id"].nunique(), 118),
        ("Distinct categories", items["category_id"].nunique(), 51),
        ("Distinct departments", items["department_id"].nunique(), 11),
        (
            "Distinct destinations",
            len(orders[list(DESTINATION_COLUMNS)].drop_duplicates()),
            3_772,
        ),
        (
            "Distinct customer segments",
            orders["customer_segment"].nunique(),
            3,
        ),
        (
            "Distinct order statuses",
            orders["order_status_source"].nunique(),
            9,
        ),
    )

    for check, actual, expected in count_checks:

        report.add(
            check,
            int(actual != expected),
            "checks",
            detail=f"Actual={actual}; Expected={expected}",
        )

    actual_outcomes = (
        orders["delivery_status_source"]
        .value_counts()
        .to_dict()
    )

    report.add(
        "Fulfilment outcome distribution",
        int(actual_outcomes != EXPECTED_OUTCOMES),
        "checks",
    )

    actual_modes = (
        orders["shipping_mode"]
        .value_counts()
        .to_dict()
    )

    report.add(
        "Shipping mode distribution",
        int(actual_modes != EXPECTED_SHIPPING_MODES),
        "checks",
    )

    # Preserve the complete historical calendar boundary.

    calendar_start = pd.Timestamp("2015-01-01")
    calendar_end = pd.Timestamp("2018-02-06")

    for column in ("order_datetime", "shipping_datetime"):

        dates = orders[column].dt.normalize()

        report.add(
            f"Calendar coverage: {column}",
            (
                dates.lt(calendar_start)
                | dates.gt(calendar_end)
            ).sum(),
            "orders",
        )

    # Category names must not replace category identifiers.

    electronics_ids = set(
        items.loc[
            items["category_name"].eq("Electronics"),
            "category_id",
        ]
    )

    report.add(
        "Distinct Electronics category IDs",
        int(electronics_ids != {13, 37}),
        "checks",
        detail="Category IDs 13 and 37 must remain distinct.",
    )

    for column, expected in EXPECTED_TOTALS.items():

        pandas_total = float(items[column].sum())

        precise_total = math.fsum(items[column])

        source_difference = abs(
            precise_total - expected
        )

        summation_difference = abs(
            pandas_total - precise_total
        )

        report.add(
            f"Financial baseline: {column}",
            int(source_difference > AGGREGATE_TOLERANCE),
            "checks",
            detail=(
                f"Actual={precise_total:.15f}; "
                f"Expected={expected:.15f}; "
                f"Absolute difference={source_difference:.12g}; "
                f"Tolerance={AGGREGATE_TOLERANCE}"
            ),
        )

        report.add(
            f"Floating-point summation: {column}",
            int(summation_difference > AGGREGATE_TOLERANCE),
            "checks",
            detail=(
                f"Pandas vs math.fsum difference="
                f"{summation_difference:.12g}"
            ),
        )

    report.ensure_passed()


def validate_core(
    core: CoreDatasets,
    full_source: bool = False,
) -> pd.DataFrame:
    """Validate core datasets before warehouse loading."""

    report = QualityReport()

    validate_structure(core, report)

    validate_shipping(
        core.orders,
        report,
    )

    validate_product_hierarchy(
        core.order_items,
        report,
    )

    validate_financial_values(
        core.order_items,
        report,
    )

    if full_source:

        validate_initial_baselines(
            core,
            report,
        )

    report.ensure_passed()

    return report.to_frame()


def verify_outlier_reference(core, report):
    """Verify existing Phase 2 flag coverage without removing items."""

    flags = pd.read_parquet(
        PROCESSED_DIR / "item_outlier_flags.parquet",
        columns=["order_item_id", "any_iqr_flag"],
    )

    item_ids = core.order_items["order_item_id"]

    report.add(
        "Duplicate outlier reference IDs",
        flags["order_item_id"].duplicated().sum(),
        "items",
    )

    report.add(
        "Missing outlier reference values",
        flags.isna().sum().sum(),
        "values",
    )

    report.add(
        "Missing item flag coverage",
        (~item_ids.isin(flags["order_item_id"])).sum(),
        "items",
    )

    report.add(
        "Unexpected flag reference IDs",
        (~flags["order_item_id"].isin(item_ids)).sum(),
        "items",
    )

    report.ensure_passed()

    flagged_count = int(flags["any_iqr_flag"].sum())

    report.add(
        "Initial outlier flag count",
        int(flagged_count != 25_789),
        "checks",
        detail=f"Actual={flagged_count}; Expected=25789",
    )

    report.add(
        "Items with at least one IQR flag",
        flagged_count,
        "items",
        severity="INFO",
        detail="Existing Phase 2 flags; no records removed.",
    )

    report.ensure_passed()


def verify_actual_core_validation():
    """Validate the complete source and save aggregate evidence."""

    metadata = inspect_source()

    with get_connection() as connection:

        try:

            batch_id = create_batch(
                connection,
                metadata,
            )

            staging_result = load_staging(
                connection=connection,
                batch_id=batch_id,
                metadata=metadata,
                expected_column_count=(
                    EXPECTED_SOURCE_COLUMN_COUNT
                ),
                expected_row_count=(
                    EXPECTED_SOURCE_ROW_COUNT
                ),
            )

            print("Source staging: PASS")

            core = transform_staged_batch(
                connection,
                batch_id,
            )

            print("Core transformation: PASS")

            if (
                core.source_row_count
                != staging_result.staged_row_count
            ):

                raise DataQualityError(
                    "Staging-to-core row count mismatch."
                )

            results = validate_core(
                core,
                full_source=True,
            )

            reconcile_core_references(core)

            print("Exact Phase 2 reconciliation: PASS")

            extra_report = QualityReport()

            extra_report.add(
                "Exact Phase 2 core reconciliation",
                0,
                "checks",
            )

            verify_outlier_reference(
                core,
                extra_report,
            )

            results = pd.concat(
                [
                    results,
                    extra_report.to_frame(),
                ],
                ignore_index=True,
            )

        finally:

            connection.rollback()

    print("\nDATA QUALITY RESULTS\n")

    print(
        results[
            ["check", "status", "affected_count"]
        ].to_string(index=False)
    )

    print("\nFINANCIAL RECONCILIATION\n")

    financial_results = results[
        results["check"].str.startswith(
            (
                "Financial baseline:",
                "Floating-point summation:",
            )
        )
    ]

    for row in financial_results.itertuples(index=False):

        print(f"{row.check}: {row.status}")
        print(row.detail)

    print("\nVALIDATION SUMMARY")

    for status in ("PASS", "WARN", "INFO", "FAIL"):

        count = int(
            results["status"].eq(status).sum()
        )

        print(f"{status}: {count}")

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    results.to_csv(
        REPORT_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"\nBatch ID: {batch_id}")
    print("Core data quality verification successful.")
    print("Verification transaction rolled back.")

    print(
        "Report saved:",
        REPORT_PATH.relative_to(PROJECT_ROOT),
    )


if __name__ == "__main__":

    try:

        verify_actual_core_validation()

    except DataQualityError as exc:

        print(f"Data quality validation failed: {exc}")

        raise SystemExit(1) from None

    except Exception as exc:

        print(
            "Verification failed: "
            f"{type(exc).__name__}"
        )

        raise SystemExit(1) from None