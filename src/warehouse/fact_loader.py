"""Warehouse fact loading for the ShipSense 360 ETL pipeline."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import pandas as pd

from psycopg import Connection, sql

from config.source_columns import (
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
)

from src.etl.batch_manager import create_batch

from src.etl.transform import (
    CoreDatasets,
    reconcile_core_references,
    transform_staged_batch,
)

from src.ingestion.extract import inspect_source
from src.ingestion.staging_loader import load_staging

from src.validation.core_validation import (
    EXPECTED_OUTCOMES,
    EXPECTED_SHIPPING_MODES,
    validate_core,
)

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    DimensionLookups,
    get_dimension_lookups,
    load_dimensions,
    read_dimension_state,
    resolve_dimension_key,
)


EXPECTED_ORDER_FACT_COUNT = 65_752

EXPECTED_LATE_ORDER_COUNT = 36_048

EXPECTED_CANCELLED_ORDER_COUNT = 2_855


SHARED_DIMENSION_KEY_COLUMNS = (
    "order_date_key",
    "shipping_date_key",
    "shipping_mode_key",
    "destination_key",
    "customer_segment_key",
    "fulfillment_outcome_key",
    "order_status_key",
)


ORDER_FACT_COLUMNS = (
    "order_id",
    "customer_id",
    *SHARED_DIMENSION_KEY_COLUMNS,
    "order_datetime",
    "shipping_datetime",
    "order_count",
    "actual_shipping_calendar_days",
    "scheduled_shipping_days",
    "shipping_days_difference",
    "late_delivery_risk_source",
    "is_shipping_cancelled",
)


class FactLoadError(RuntimeError):
    """Raised when fact loading or reconciliation fails."""


@dataclass(frozen=True)
class FactLoadResult:
    """Verified results of a fact loading operation."""

    table: str
    source_rows: int
    inserted_rows: int
    existing_rows: int
    total_rows: int


def build_order_fact_rows(
    orders: pd.DataFrame,
    lookups: DimensionLookups,
) -> Iterator[tuple]:
    """Resolve dimension keys and prepare order-level fact records."""

    for order in orders.itertuples(index=False):

        order_date_key = resolve_dimension_key(
            lookups,
            "dim_date",
            order.order_datetime.date(),
        )

        shipping_date_key = resolve_dimension_key(
            lookups,
            "dim_date",
            order.shipping_datetime.date(),
        )

        shipping_mode_key = resolve_dimension_key(
            lookups,
            "dim_shipping_mode",
            order.shipping_mode,
        )

        destination_key = resolve_dimension_key(
            lookups,
            "dim_destination",
            order.market,
            order.order_region,
            order.order_country,
            order.order_state,
            order.order_city,
        )

        customer_segment_key = resolve_dimension_key(
            lookups,
            "dim_customer_segment",
            order.customer_segment,
        )

        fulfillment_outcome_key = resolve_dimension_key(
            lookups,
            "dim_fulfillment_outcome",
            order.delivery_status_source,
        )

        order_status_key = resolve_dimension_key(
            lookups,
            "dim_order_status",
            order.order_status_source,
        )

        yield (
            int(order.order_id),
            int(order.customer_id),
            order_date_key,
            shipping_date_key,
            shipping_mode_key,
            destination_key,
            customer_segment_key,
            fulfillment_outcome_key,
            order_status_key,
            order.order_datetime.to_pydatetime(),
            order.shipping_datetime.to_pydatetime(),
            1,
            int(order.actual_shipping_calendar_days),
            int(order.scheduled_shipping_days),
            int(order.shipping_days_difference),
            int(order.late_delivery_risk_source),
            bool(order.is_shipping_cancelled),
        )


def load_fact_rows(
    connection: Connection,
    table: str,
    columns: tuple[str, ...],
    business_key: str,
    rows: Iterable[tuple],
    expected_rows: int,
    full_source: bool = False,
) -> FactLoadResult:
    """Bulk load facts and reconcile every incoming record.

    New business keys are inserted. Identical existing facts are
    retained. Conflicting existing facts cause a validation failure.

    The caller owns transaction commit and rollback. After any error,
    the caller must roll back the transaction.
    """

    if connection.autocommit:
        raise FactLoadError(
            "Fact loading requires transaction control."
        )

    if expected_rows <= 0:
        raise FactLoadError(
            "Fact loading requires non-empty source records."
        )

    target = sql.Identifier(
        "warehouse",
        table,
    )

    temp_name = f"tmp_{table}_load"

    temp_table = sql.Identifier(
        "pg_temp",
        temp_name,
    )

    column_identifiers = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in columns
    )

    key_identifier = sql.Identifier(
        business_key
    )

    incoming_rows = 0

    with connection.cursor() as cursor:

        # Create a temporary table using the target data types.
        # The warehouse identity column is deliberately excluded.

        cursor.execute(
            sql.SQL(
                """
                CREATE TEMP TABLE {}
                ON COMMIT DROP AS
                SELECT {}
                FROM {}
                WITH NO DATA;
                """
            ).format(
                sql.Identifier(temp_name),
                column_identifiers,
                target,
            )
        )

        cursor.execute(
            sql.SQL(
                """
                ALTER TABLE {}
                ADD PRIMARY KEY ({});
                """
            ).format(
                temp_table,
                key_identifier,
            )
        )

        # Bulk load incoming fact records.

        copy_query = sql.SQL(
            """
            COPY {} ({})
            FROM STDIN
            """
        ).format(
            temp_table,
            column_identifiers,
        )

        with cursor.copy(copy_query) as copy:

            for row in rows:

                if len(row) != len(columns):
                    raise FactLoadError(
                        f"{table}: invalid fact record width."
                    )

                copy.write_row(row)

                incoming_rows += 1

        if incoming_rows != expected_rows:
            raise FactLoadError(
                f"{table}: source fact count mismatch."
            )

        cursor.execute(
            sql.SQL(
                "SELECT COUNT(*) FROM {};"
            ).format(temp_table)
        )

        temporary_count = cursor.fetchone()[0]

        if temporary_count != expected_rows:
            raise FactLoadError(
                f"{table}: temporary table count mismatch."
            )

        # Insert new business keys without replacing existing facts.

        cursor.execute(
            sql.SQL(
                """
                INSERT INTO {} ({})
                SELECT {}
                FROM {}
                WHERE TRUE
                ON CONFLICT ({})
                DO NOTHING;
                """
            ).format(
                target,
                column_identifiers,
                column_identifiers,
                temp_table,
                key_identifier,
            )
        )

        inserted_rows = cursor.rowcount

        # Independently compare all incoming attributes against
        # the persisted target record for the same business key.

        source_columns = sql.SQL(", ").join(
            sql.Identifier("s", column)
            for column in columns
        )

        target_columns = sql.SQL(", ").join(
            sql.Identifier("f", column)
            for column in columns
        )

        cursor.execute(
            sql.SQL(
                """
                SELECT COUNT(*)
                FROM {} AS s
                LEFT JOIN {} AS f
                    ON {} = {}
                WHERE {} IS NULL
                   OR ROW({}) IS DISTINCT FROM ROW({});
                """
            ).format(
                temp_table,
                target,
                sql.Identifier("s", business_key),
                sql.Identifier("f", business_key),
                sql.Identifier("f", business_key),
                source_columns,
                target_columns,
            )
        )

        mismatched_rows = cursor.fetchone()[0]

        if mismatched_rows != 0:
            raise FactLoadError(
                f"{table}: {mismatched_rows} missing or "
                "conflicting target records."
            )

        cursor.execute(
            sql.SQL(
                "SELECT COUNT(*) FROM {};"
            ).format(target)
        )

        total_rows = cursor.fetchone()[0]

        if (
            full_source
            and total_rows != expected_rows
        ):
            raise FactLoadError(
                f"{table}: unexpected total fact count."
            )

        # Remove the temporary table so the loader can run again
        # within the same transaction.

        cursor.execute(
            sql.SQL(
                "DROP TABLE {};"
            ).format(temp_table)
        )

    return FactLoadResult(
        table=table,
        source_rows=incoming_rows,
        inserted_rows=inserted_rows,
        existing_rows=incoming_rows - inserted_rows,
        total_rows=int(total_rows),
    )


def load_order_fulfillment(
    connection: Connection,
    core: CoreDatasets,
    full_source: bool = False,
) -> FactLoadResult:
    """Load the order fulfillment fact from validated core orders."""

    if connection.autocommit:
        raise FactLoadError(
            "Order fact loading requires transaction control."
        )

    validate_core(
        core,
        full_source=full_source,
    )

    # Read dimension mappings from the current database transaction.

    lookups = get_dimension_lookups(
        connection
    )

    return load_fact_rows(
        connection=connection,
        table="fact_order_fulfillment",
        columns=ORDER_FACT_COLUMNS,
        business_key="order_id",
        rows=build_order_fact_rows(
            core.orders,
            lookups,
        ),
        expected_rows=len(core.orders),
        full_source=full_source,
    )


def read_order_fact_keys(
    connection: Connection,
) -> dict[int, int]:
    """Read source order IDs and their warehouse surrogate keys."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT order_id, order_key
            FROM warehouse.fact_order_fulfillment;
            """
        )

        return {
            int(order_id): int(order_key)
            for order_id, order_key in cursor.fetchall()
        }


def verify_initial_order_fact(
    connection: Connection,
) -> None:
    """Validate the initial order fulfillment fact against baselines."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT order_id),
                COALESCE(SUM(order_count), 0),
                COALESCE(SUM(late_delivery_risk_source), 0),
                COUNT(*) FILTER (
                    WHERE is_shipping_cancelled
                )
            FROM warehouse.fact_order_fulfillment;
            """
        )

        actual = cursor.fetchone()

        expected = (
            EXPECTED_ORDER_FACT_COUNT,
            EXPECTED_ORDER_FACT_COUNT,
            EXPECTED_ORDER_FACT_COUNT,
            EXPECTED_LATE_ORDER_COUNT,
            EXPECTED_CANCELLED_ORDER_COUNT,
        )

        if actual != expected:
            raise FactLoadError(
                "Order-level aggregate reconciliation failed."
            )

        # Verify that no fact references a reserved unknown member.

        unknown_condition = sql.SQL(" OR ").join(
            sql.SQL("{} <= 0").format(
                sql.Identifier(column)
            )
            for column in SHARED_DIMENSION_KEY_COLUMNS
        )

        cursor.execute(
            sql.SQL(
                """
                SELECT COUNT(*)
                FROM warehouse.fact_order_fulfillment
                WHERE {};
                """
            ).format(unknown_condition)
        )

        if cursor.fetchone()[0] != 0:
            raise FactLoadError(
                "Unexpected unknown dimension references."
            )

        # Independently verify both role-playing date relationships.

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM warehouse.fact_order_fulfillment AS f
            LEFT JOIN warehouse.dim_date AS od
                ON f.order_date_key = od.date_key
            LEFT JOIN warehouse.dim_date AS sd
                ON f.shipping_date_key = sd.date_key
            WHERE od.full_date IS DISTINCT FROM
                      f.order_datetime::date
               OR sd.full_date IS DISTINCT FROM
                      f.shipping_datetime::date;
            """
        )

        if cursor.fetchone()[0] != 0:
            raise FactLoadError(
                "Order or shipping date-key reconciliation failed."
            )

        # Verify fulfillment outcome distribution.

        cursor.execute(
            """
            SELECT
                d.delivery_status_source,
                COUNT(*)
            FROM warehouse.fact_order_fulfillment AS f
            JOIN warehouse.dim_fulfillment_outcome AS d
                ON f.fulfillment_outcome_key =
                   d.fulfillment_outcome_key
            GROUP BY d.delivery_status_source;
            """
        )

        actual_outcomes = dict(
            cursor.fetchall()
        )

        if actual_outcomes != EXPECTED_OUTCOMES:
            raise FactLoadError(
                "Fulfillment outcome distribution mismatch."
            )

        # Verify shipping mode distribution.

        cursor.execute(
            """
            SELECT
                d.shipping_mode,
                COUNT(*)
            FROM warehouse.fact_order_fulfillment AS f
            JOIN warehouse.dim_shipping_mode AS d
                ON f.shipping_mode_key = d.shipping_mode_key
            GROUP BY d.shipping_mode;
            """
        )

        actual_modes = dict(
            cursor.fetchall()
        )

        if actual_modes != EXPECTED_SHIPPING_MODES:
            raise FactLoadError(
                "Shipping mode distribution mismatch."
            )


def verify_actual_order_fact_load() -> None:
    """Verify the full-source order fact load and roll back."""

    metadata = inspect_source()

    with get_connection() as connection:

        try:

            initial_dimensions = read_dimension_state(
                connection
            )

            if any(initial_dimensions.values()):
                raise FactLoadError(
                    "Verification requires unknown-only dimensions."
                )

            with connection.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT
                        (
                            SELECT COUNT(*)
                            FROM warehouse.fact_order_fulfillment
                        ),
                        (
                            SELECT COUNT(*)
                            FROM warehouse.fact_order_item
                        );
                    """
                )

                if cursor.fetchone() != (0, 0):
                    raise FactLoadError(
                        "Verification requires empty fact tables."
                    )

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

            if (
                core.source_row_count
                != staging_result.staged_row_count
            ):
                raise FactLoadError(
                    "Staging-to-core count mismatch."
                )

            print("Core transformation: PASS")

            reconcile_core_references(core)

            print("Exact Phase 2 reconciliation: PASS")

            load_dimensions(
                connection,
                core,
                full_source=True,
            )

            print("Core data quality gate: PASS")
            print("Dimension loading: PASS")

            first = load_order_fulfillment(
                connection,
                core,
                full_source=True,
            )

            if (
                first.inserted_rows
                != EXPECTED_ORDER_FACT_COUNT
                or first.existing_rows != 0
            ):
                raise FactLoadError(
                    "Unexpected initial order fact insert counts."
                )

            verify_initial_order_fact(
                connection
            )

            first_keys = read_order_fact_keys(
                connection
            )

            expected_order_ids = set(
                core.orders["order_id"]
            )

            if set(first_keys) != expected_order_ids:
                raise FactLoadError(
                    "Warehouse order identifiers do not match."
                )

            if (
                len(set(first_keys.values()))
                != EXPECTED_ORDER_FACT_COUNT
                or any(
                    key <= 0
                    for key in first_keys.values()
                )
            ):
                raise FactLoadError(
                    "Invalid order fact surrogate keys."
                )

            print("\nORDER FACT LOAD RESULTS\n")

            print(
                "Source orders: "
                f"{first.source_rows:,}"
            )

            print(
                "Inserted order facts: "
                f"{first.inserted_rows:,}"
            )

            print(
                "Existing identical facts: "
                f"{first.existing_rows:,}"
            )

            print(
                "Total order fact rows: "
                f"{first.total_rows:,}"
            )

            print("Order business identifiers: PASS")
            print("Exact row-level reconciliation: PASS")
            print("Dimension key resolution: PASS")
            print("Unknown dimension references: 0")
            print("Order and shipping date roles: PASS")
            print("Order count reconciliation: PASS")
            print("Late and cancelled order counts: PASS")
            print("Fulfillment outcome distribution: PASS")
            print("Shipping mode distribution: PASS")

            # Repeat the order fact load to verify idempotent inserts.

            second = load_order_fulfillment(
                connection,
                core,
                full_source=True,
            )

            second_keys = read_order_fact_keys(
                connection
            )

            if (
                second.inserted_rows != 0
                or second.existing_rows
                != EXPECTED_ORDER_FACT_COUNT
                or second.total_rows
                != EXPECTED_ORDER_FACT_COUNT
                or first_keys != second_keys
            ):
                raise FactLoadError(
                    "Repeated order fact load failed."
                )

            verify_initial_order_fact(
                connection
            )

            print("\nREPEATED LOAD RESULTS\n")

            print(
                "New facts inserted: "
                f"{second.inserted_rows:,}"
            )

            print(
                "Existing identical facts: "
                f"{second.existing_rows:,}"
            )

            print(
                "Total order fact rows: "
                f"{second.total_rows:,}"
            )

            print("Duplicate fact prevention: PASS")
            print("Stable order surrogate keys: PASS")
            print("Repeated reconciliation: PASS")

            print(f"\nBatch ID: {batch_id}")

            print(
                "Order fulfillment fact verification successful."
            )

        finally:

            connection.rollback()

    print("Verification transaction rolled back.")


if __name__ == "__main__":

    try:

        verify_actual_order_fact_load()

    except Exception as exc:

        if isinstance(exc, FactLoadError):

            print(f"Order fact verification failed: {exc}")

        else:

            print(
                "Order fact verification failed: "
                f"{type(exc).__name__}"
            )

        raise SystemExit(1) from None