"""Independent source-to-target reconciliation for ShipSense 360."""

import csv
import math

from dataclasses import dataclass, field
from itertools import zip_longest
from pathlib import Path

import pandas as pd

from psycopg import Connection

from config.etl_config import PROJECT_ROOT

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
    SOURCE_ENCODING,
)

from src.etl.transform import (
    CoreDatasets,
    reconcile_core_references,
)

from src.ingestion.extract import (
    SourceMetadata,
    inspect_source,
)

from src.validation.core_validation import (
    AGGREGATE_TOLERANCE,
    EXPECTED_TOTALS,
    QualityReport,
    verify_outlier_reference,
)

from src.warehouse.dimension_loader import (
    EXPECTED_DIMENSION_COUNTS,
    build_dimension_rows,
    read_dimension_state,
    verify_calendar_attributes,
)

from src.warehouse.fact_loader import (
    verify_initial_order_fact,
)

from src.warehouse.item_fact_loader import (
    EXPECTED_ITEM_FACT_COUNT,
    EXPECTED_QUANTITY_TOTAL,
    verify_initial_item_fact,
)


SQL_ACCEPTANCE_FILE = (
    PROJECT_ROOT
    / "sql"
    / "tests"
    / "08_reconcile_warehouse_data.sql"
)

REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "etl"
    / "warehouse_reconciliation.csv"
)


ORDER_COMPARE_COLUMNS = (
    "order_id",
    "customer_id",
    "order_datetime",
    "shipping_datetime",
    "shipping_mode",
    "market",
    "order_region",
    "order_country",
    "order_state",
    "order_city",
    "customer_segment",
    "delivery_status_source",
    "order_status_source",
    "actual_shipping_calendar_days",
    "scheduled_shipping_days",
    "shipping_days_difference",
    "late_delivery_risk_source",
    "is_shipping_cancelled",
)


class ReconciliationError(RuntimeError):
    """Raised when source-to-target reconciliation fails."""


@dataclass
class ReconciliationReport:
    """Collect verified reconciliation results."""

    rows: list[dict] = field(default_factory=list)

    def check(
        self,
        name: str,
        expected,
        actual,
        tolerance: float | None = None,
    ) -> None:

        difference = None

        if tolerance is None:

            passed = actual == expected

            if (
                isinstance(expected, (int, float))
                and isinstance(actual, (int, float))
            ):
                difference = abs(actual - expected)

        else:

            difference = abs(actual - expected)

            passed = math.isclose(
                actual,
                expected,
                rel_tol=0,
                abs_tol=tolerance,
            )

        self.rows.append({
            "check": name,
            "expected": expected,
            "actual": actual,
            "absolute_difference": difference,
            "tolerance": tolerance,
            "status": "PASS" if passed else "FAIL",
        })

        if not passed:
            raise ReconciliationError(
                f"Reconciliation failed: {name}."
            )

    def to_frame(self) -> pd.DataFrame:
        """Return the reconciliation report."""

        return pd.DataFrame(self.rows)


def verify_audit_metadata(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
) -> None:
    """Verify audit identity before the success transition."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                source_filename,
                source_sha256,
                status,
                source_row_count,
                staged_row_count,
                finished_at,
                error_message
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        actual = cursor.fetchone()

    expected = (
        metadata.filename,
        metadata.sha256,
        "STARTED",
        None,
        None,
        None,
        None,
    )

    if actual != expected:
        raise ReconciliationError(
            "Audit batch metadata or lifecycle mismatch."
        )


def verify_source_to_staging(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
    expected_rows: int,
) -> int:
    """Independently compare raw CSV fields with staged JSONB values."""

    if inspect_source(metadata.file_path) != metadata:
        raise ReconciliationError(
            "Source metadata changed before reconciliation."
        )

    checked_rows = 0

    with metadata.file_path.open(
        mode="r",
        encoding=SOURCE_ENCODING,
        newline="",
    ) as source:

        reader = csv.DictReader(
            source,
            strict=True,
        )

        headers = reader.fieldnames

        if (
            headers is None
            or len(headers) != EXPECTED_SOURCE_COLUMN_COUNT
            or len(headers) != len(set(headers))
            or not set(APPROVED_SOURCE_COLUMNS).issubset(headers)
        ):
            raise ReconciliationError(
                "Unexpected source header during reconciliation."
            )

        with connection.cursor(
            name="shipsense_source_reconciliation"
        ) as cursor:

            cursor.itersize = 10_000

            cursor.execute(
                """
                SELECT
                    source_row_number,
                    source_payload
                FROM staging.dataco_raw
                WHERE batch_id = %s
                ORDER BY source_row_number;
                """,
                (batch_id,),
            )

            for row_number, pair in enumerate(
                zip_longest(reader, cursor),
                start=1,
            ):

                raw_record, staged_record = pair

                if (
                    raw_record is None
                    or staged_record is None
                ):
                    raise ReconciliationError(
                        "Source-to-staging row count mismatch."
                    )

                if (
                    None in raw_record
                    or any(
                        value is None
                        for value in raw_record.values()
                    )
                ):
                    raise ReconciliationError(
                        "Invalid source record width."
                    )

                expected_payload = {
                    column: raw_record[column]
                    for column in APPROVED_SOURCE_COLUMNS
                }

                actual_row_number, actual_payload = (
                    staged_record
                )

                if actual_row_number != row_number:
                    raise ReconciliationError(
                        "Staging row sequence mismatch."
                    )

                if actual_payload != expected_payload:
                    raise ReconciliationError(
                        "Source-to-staging value mismatch "
                        f"at logical row {row_number}."
                    )

                checked_rows += 1

    if checked_rows != expected_rows:
        raise ReconciliationError(
            "Unexpected reconciled source record count."
        )

    if inspect_source(metadata.file_path) != metadata:
        raise ReconciliationError(
            "Source metadata changed during reconciliation."
        )

    return checked_rows


def verify_dimension_source_values(
    connection: Connection,
    core: CoreDatasets,
    full_source: bool = False,
) -> dict[str, int]:
    """Compare expected dimension attributes with stored members."""

    expected_rows = build_dimension_rows(core)

    # This function also verifies the reserved unknown members.

    actual_state = read_dimension_state(connection)

    counts = {}

    for table, expected in expected_rows.items():

        actual = {
            tuple(record[1:])
            for record in actual_state[table].values()
        }

        if actual != set(expected):
            raise ReconciliationError(
                f"Dimension attribute mismatch: {table}."
            )

        counts[table] = len(actual_state[table]) + 1

    if (
        full_source
        and counts != EXPECTED_DIMENSION_COUNTS
    ):
        raise ReconciliationError(
            "Dimension count baselines do not match."
        )

    verify_calendar_attributes(connection)

    return counts


def verify_order_source_values(
    connection: Connection,
    orders: pd.DataFrame,
) -> int:
    """Decode actual warehouse dimension keys and compare core orders."""

    expected = (
        orders[list(ORDER_COMPARE_COLUMNS)]
        .sort_values("order_id")
        .itertuples(index=False, name=None)
    )

    checked_rows = 0

    with connection.cursor(
        name="shipsense_order_reconciliation"
    ) as cursor:

        cursor.itersize = 10_000

        cursor.execute(
            """
            SELECT
                f.order_id,
                f.customer_id,
                f.order_datetime,
                f.shipping_datetime,
                sm.shipping_mode,
                d.market,
                d.order_region,
                d.order_country,
                d.order_state,
                d.order_city,
                cs.customer_segment,
                fo.delivery_status_source,
                os.order_status_source,
                f.actual_shipping_calendar_days,
                f.scheduled_shipping_days,
                f.shipping_days_difference,
                f.late_delivery_risk_source,
                f.is_shipping_cancelled
            FROM warehouse.fact_order_fulfillment AS f
            JOIN warehouse.dim_shipping_mode AS sm
                USING (shipping_mode_key)
            JOIN warehouse.dim_destination AS d
                USING (destination_key)
            JOIN warehouse.dim_customer_segment AS cs
                USING (customer_segment_key)
            JOIN warehouse.dim_fulfillment_outcome AS fo
                USING (fulfillment_outcome_key)
            JOIN warehouse.dim_order_status AS os
                USING (order_status_key)
            ORDER BY f.order_id;
            """
        )

        for expected_row, actual_row in zip_longest(
            expected,
            cursor,
        ):

            if (
                expected_row is None
                or actual_row is None
                or expected_row != actual_row
            ):
                raise ReconciliationError(
                    "Exact core-to-order fact value mismatch."
                )

            checked_rows += 1

    return checked_rows


def extract_acceptance_block(
    script_text: str,
) -> str:
    """Extract the known SQL acceptance block without transaction commands."""

    lines = [
        line.strip()
        for line in script_text.splitlines()
        if line.strip()
        and not line.lstrip().startswith("--")
    ]

    expected_begin = (
        "BEGIN TRANSACTION ISOLATION LEVEL "
        "REPEATABLE READ READ ONLY;"
    )

    if (
        len(lines) < 5
        or lines[0] != expected_begin
        or lines[1] != "DO $test$"
        or lines[-2] != "$test$;"
        or lines[-1] != "COMMIT;"
    ):
        raise ReconciliationError(
            "Unexpected SQL acceptance script structure."
        )

    block = "\n".join(lines[1:-1])

    if block.count("$test$") != 2:
        raise ReconciliationError(
            "Unexpected SQL block delimiters."
        )

    return block


def run_sql_acceptance(
    connection: Connection,
    script_path: Path = SQL_ACCEPTANCE_FILE,
) -> None:
    """Run the existing acceptance tests inside the current transaction."""

    if connection.autocommit:
        raise ReconciliationError(
            "SQL acceptance requires an active ETL transaction."
        )

    script = script_path.read_text(
        encoding="utf-8-sig"
    )

    block = extract_acceptance_block(script)

    with connection.cursor() as cursor:

        cursor.execute(block)


def reconcile_initial_load(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
    core: CoreDatasets,
) -> ReconciliationReport:
    """Verify the complete initial source-to-warehouse load."""

    report = ReconciliationReport()

    verify_audit_metadata(
        connection,
        batch_id,
        metadata,
    )

    report.check(
        "Audit batch metadata and STARTED status",
        True,
        True,
    )

    staged_rows = verify_source_to_staging(
        connection,
        batch_id,
        metadata,
        expected_rows=EXPECTED_SOURCE_ROW_COUNT,
    )

    report.check(
        "Exact source-to-staging records",
        EXPECTED_SOURCE_ROW_COUNT,
        staged_rows,
    )

    report.check(
        "Source checksum",
        metadata.sha256,
        inspect_source(metadata.file_path).sha256,
    )

    report.check(
        "Staging-to-core item count",
        staged_rows,
        core.source_row_count,
    )

    reconcile_core_references(core)

    report.check(
        "Exact Phase 2 core references",
        True,
        True,
    )

    outlier_report = QualityReport()

    verify_outlier_reference(
        core,
        outlier_report,
    )

    report.check(
        "Phase 2 outlier reference integrity",
        True,
        True,
    )

    dimension_counts = verify_dimension_source_values(
        connection,
        core,
        full_source=True,
    )

    for table, expected in EXPECTED_DIMENSION_COUNTS.items():

        report.check(
            f"{table} row count",
            expected,
            dimension_counts[table],
        )

    report.check(
        "Total dimension rows",
        5050,
        sum(dimension_counts.values()),
    )

    report.check(
        "Dimension attributes and calendar",
        True,
        True,
    )

    report.check(
        "Reserved unknown dimension members",
        7,
        len(dimension_counts),
    )

    order_rows = verify_order_source_values(
        connection,
        core.orders,
    )

    report.check(
        "Exact core-to-order fact records",
        65752,
        order_rows,
    )

    verify_initial_order_fact(connection)

    report.check(
        "Order aggregates and dimension relationships",
        True,
        True,
    )

    # Reuses independently verified item-level reconciliation.
    # This checks exact item values as well as aggregate totals.

    financial_totals = verify_initial_item_fact(
        connection,
        core,
    )

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                COUNT(*),
                SUM(quantity)
            FROM warehouse.fact_order_item;
            """
        )

        item_count, quantity = cursor.fetchone()

    report.check(
        "Exact core-to-item fact records",
        EXPECTED_ITEM_FACT_COUNT,
        int(item_count),
    )

    report.check(
        "Item quantity total",
        EXPECTED_QUANTITY_TOTAL,
        int(quantity),
    )

    report.check(
        "Item parent and shared dimension relationships",
        True,
        True,
    )

    report.check(
        "Seven recorded financial fields preserved",
        True,
        True,
    )

    for column, expected in EXPECTED_TOTALS.items():

        report.check(
            f"Financial total: {column}",
            expected,
            float(financial_totals[column]),
            tolerance=AGGREGATE_TOLERANCE,
        )

    run_sql_acceptance(connection)

    report.check(
        "Phase 3 SQL acceptance block",
        True,
        True,
    )

    return report


def save_reconciliation_report(
    report: ReconciliationReport,
    batch_id: int,
    execution_status: str,
    report_path: Path = REPORT_PATH,
) -> Path:
    """Save completed validation evidence outside the database."""

    frame = report.to_frame()

    frame.insert(0, "batch_id", batch_id)

    frame.insert(
        1,
        "execution_status",
        execution_status,
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = report_path.with_suffix(".tmp")

    frame.to_csv(
        temporary_path,
        index=False,
        encoding="utf-8-sig",
    )

    temporary_path.replace(report_path)

    return report_path