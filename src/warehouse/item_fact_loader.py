"""Order item fact loading for the ShipSense 360 ETL pipeline."""

import math

from collections.abc import Iterator
from itertools import zip_longest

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
    AGGREGATE_TOLERANCE,
    EXPECTED_TOTALS,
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

from src.warehouse.fact_loader import (
    FactLoadError,
    FactLoadResult,
    ORDER_FACT_COLUMNS,
    SHARED_DIMENSION_KEY_COLUMNS,
    build_order_fact_rows,
    load_fact_rows,
    load_order_fulfillment,
    verify_initial_order_fact,
)


EXPECTED_ITEM_FACT_COUNT = 180_519

EXPECTED_QUANTITY_TOTAL = 384_079


ITEM_FINANCIAL_COLUMNS = (
    "recorded_unit_price",
    "recorded_line_sales",
    "recorded_discount_amount",
    "recorded_net_amount",
    "recorded_item_profit",
    "reported_discount_rate",
    "reported_profit_ratio",
)


ITEM_FACT_COLUMNS = (
    "order_item_id",
    "order_id",
    "product_key",
    *SHARED_DIMENSION_KEY_COLUMNS,
    "quantity",
    *ITEM_FINANCIAL_COLUMNS,
)


ITEM_SOURCE_VALUE_COLUMNS = (
    "order_item_id",
    "order_id",
    "product_id",
    "quantity",
    *ITEM_FINANCIAL_COLUMNS,
)


ParentOrderKeys = dict[int, tuple[int, ...]]


def read_validated_parent_keys(
    connection: Connection,
    orders: pd.DataFrame,
    lookups: DimensionLookups,
) -> ParentOrderKeys:
    """Verify parent facts against core orders and return shared keys."""

    expected = {
        row[0]: row
        for row in build_order_fact_rows(
            orders,
            lookups,
        )
    }

    if len(expected) != len(orders):
        raise FactLoadError(
            "Duplicate parent order identifiers."
        )

    if not expected:
        raise FactLoadError(
            "No parent orders available."
        )

    columns = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in ORDER_FACT_COLUMNS
    )

    with connection.cursor() as cursor:

        cursor.execute(
            sql.SQL(
                """
                SELECT {}
                FROM warehouse.fact_order_fulfillment
                WHERE order_id = ANY(%s::bigint[]);
                """
            ).format(columns),
            (list(expected),),
        )

        actual = {
            row[0]: row
            for row in cursor.fetchall()
        }

    if set(actual) != set(expected):
        raise FactLoadError(
            "Missing parent order facts."
        )

    key_positions = [
        ORDER_FACT_COLUMNS.index(column)
        for column in SHARED_DIMENSION_KEY_COLUMNS
    ]

    parent_keys = {}

    for order_id, expected_row in expected.items():

        actual_row = actual[order_id]

        if actual_row != expected_row:
            raise FactLoadError(
                "Parent order fact differs from validated core."
            )

        shared_keys = tuple(
            int(actual_row[position])
            for position in key_positions
        )

        if any(key <= 0 for key in shared_keys):
            raise FactLoadError(
                "Invalid parent dimension keys."
            )

        parent_keys[order_id] = shared_keys

    return parent_keys


def build_item_fact_rows(
    items: pd.DataFrame,
    parent_keys: ParentOrderKeys,
    lookups: DimensionLookups,
) -> Iterator[tuple]:
    """Prepare item facts without changing source financial values."""

    for item in items.itertuples(index=False):

        order_id = int(item.order_id)

        shared_keys = parent_keys.get(order_id)

        if shared_keys is None:
            raise FactLoadError(
                "Missing parent order for item."
            )

        if (
            len(shared_keys)
            != len(SHARED_DIMENSION_KEY_COLUMNS)
            or any(key <= 0 for key in shared_keys)
        ):
            raise FactLoadError(
                "Invalid parent dimension keys."
            )

        product_key = resolve_dimension_key(
            lookups,
            "dim_product",
            int(item.product_id),
        )

        financial_values = tuple(
            float(getattr(item, column))
            for column in ITEM_FINANCIAL_COLUMNS
        )

        if not all(
            math.isfinite(value)
            for value in financial_values
        ):
            raise FactLoadError(
                "Non-finite item financial values."
            )

        yield (
            int(item.order_item_id),
            order_id,
            product_key,
            *shared_keys,
            int(item.quantity),
            *financial_values,
        )


def verify_item_relationships(
    connection: Connection,
) -> None:
    """Verify parent relationships and shared dimension consistency."""

    conditions = [
        sql.SQL("p.order_id IS NULL"),
        sql.SQL("i.product_key <= 0"),
    ]

    for column in SHARED_DIMENSION_KEY_COLUMNS:

        conditions.append(
            sql.SQL(
                "{} <= 0 OR {} IS DISTINCT FROM {}"
            ).format(
                sql.Identifier("i", column),
                sql.Identifier("i", column),
                sql.Identifier("p", column),
            )
        )

    with connection.cursor() as cursor:

        cursor.execute(
            sql.SQL(
                """
                SELECT COUNT(*)
                FROM warehouse.fact_order_item AS i
                LEFT JOIN warehouse.fact_order_fulfillment AS p
                    ON i.order_id = p.order_id
                WHERE {};
                """
            ).format(
                sql.SQL(" OR ").join(conditions)
            )
        )

        invalid_rows = cursor.fetchone()[0]

    if invalid_rows != 0:
        raise FactLoadError(
            f"{invalid_rows} item facts have invalid "
            "parent or dimension relationships."
        )


def load_order_items(
    connection: Connection,
    core: CoreDatasets,
    full_source: bool = False,
) -> FactLoadResult:
    """Load validated item facts using the reusable bulk fact loader."""

    if connection.autocommit:
        raise FactLoadError(
            "Item fact loading requires transaction control."
        )

    validate_core(
        core,
        full_source=full_source,
    )

    lookups = get_dimension_lookups(
        connection
    )

    parent_keys = read_validated_parent_keys(
        connection,
        core.orders,
        lookups,
    )

    result = load_fact_rows(
        connection=connection,
        table="fact_order_item",
        columns=ITEM_FACT_COLUMNS,
        business_key="order_item_id",
        rows=build_item_fact_rows(
            core.order_items,
            parent_keys,
            lookups,
        ),
        expected_rows=len(core.order_items),
        full_source=full_source,
    )

    verify_item_relationships(connection)

    return result


def read_item_fact_keys(
    connection: Connection,
) -> dict[int, int]:
    """Return source item IDs and warehouse surrogate keys."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT order_item_id, order_item_key
            FROM warehouse.fact_order_item;
            """
        )

        return {
            int(item_id): int(item_key)
            for item_id, item_key in cursor.fetchall()
        }


def verify_item_source_values(
    connection: Connection,
    items: pd.DataFrame,
) -> int:
    """Compare all item identifiers, quantities and financial values.

    Intended for a complete target dataset, not a partial batch.
    Reads PostgreSQL results incrementally.
    """

    expected = (
        items[list(ITEM_SOURCE_VALUE_COLUMNS)]
        .sort_values("order_item_id")
        .itertuples(index=False, name=None)
    )

    financial_columns = sql.SQL(", ").join(
        sql.Identifier("i", column)
        for column in ITEM_FINANCIAL_COLUMNS
    )

    checked_rows = 0

    with connection.cursor(
        name="shipsense_item_reconciliation"
    ) as cursor:

        cursor.itersize = 10_000

        cursor.execute(
            sql.SQL(
                """
                SELECT
                    i.order_item_id,
                    i.order_id,
                    p.product_id,
                    i.quantity,
                    {}
                FROM warehouse.fact_order_item AS i
                JOIN warehouse.dim_product AS p
                    ON i.product_key = p.product_key
                ORDER BY i.order_item_id;
                """
            ).format(financial_columns)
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
                raise FactLoadError(
                    "Exact core-to-item fact "
                    "value reconciliation failed."
                )

            checked_rows += 1

    return checked_rows


def verify_initial_item_fact(
    connection: Connection,
    core: CoreDatasets,
) -> dict[str, float]:
    """Verify the complete initial item fact against source baselines."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT order_item_id),
                COUNT(DISTINCT order_id),
                COALESCE(SUM(quantity), 0)
            FROM warehouse.fact_order_item;
            """
        )

        actual_counts = cursor.fetchone()

        expected_counts = (
            EXPECTED_ITEM_FACT_COUNT,
            EXPECTED_ITEM_FACT_COUNT,
            len(core.orders),
            EXPECTED_QUANTITY_TOTAL,
        )

        if actual_counts != expected_counts:
            raise FactLoadError(
                "Item-level count or quantity reconciliation failed."
            )

        cursor.execute(
            sql.SQL(
                "SELECT {} FROM warehouse.fact_order_item;"
            ).format(
                sql.SQL(", ").join(
                    sql.SQL("SUM({})").format(
                        sql.Identifier(column)
                    )
                    for column in EXPECTED_TOTALS
                )
            )
        )

        financial_totals = dict(
            zip(
                EXPECTED_TOTALS,
                cursor.fetchone(),
            )
        )

    for column, expected in EXPECTED_TOTALS.items():

        actual = financial_totals[column]

        if actual is None or not math.isclose(
            actual,
            expected,
            rel_tol=0,
            abs_tol=AGGREGATE_TOLERANCE,
        ):
            raise FactLoadError(
                f"Financial aggregate mismatch: {column}."
            )

    verify_item_relationships(connection)

    checked_rows = verify_item_source_values(
        connection,
        core.order_items,
    )

    if checked_rows != EXPECTED_ITEM_FACT_COUNT:
        raise FactLoadError(
            "Unexpected reconciled item count."
        )

    return financial_totals


def verify_actual_item_fact_load() -> None:
    """Verify both warehouse facts using the full source and roll back."""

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

            order_result = load_order_fulfillment(
                connection,
                core,
                full_source=True,
            )

            verify_initial_order_fact(
                connection
            )

            print(
                "Order facts loaded: "
                f"{order_result.total_rows:,}"
            )

            first = load_order_items(
                connection,
                core,
                full_source=True,
            )

            if (
                first.inserted_rows != EXPECTED_ITEM_FACT_COUNT
                or first.existing_rows != 0
            ):
                raise FactLoadError(
                    "Unexpected initial item insert counts."
                )

            totals = verify_initial_item_fact(
                connection,
                core,
            )

            first_keys = read_item_fact_keys(
                connection
            )

            if set(first_keys) != set(
                core.order_items["order_item_id"]
            ):
                raise FactLoadError(
                    "Warehouse item identifiers do not match."
                )

            if (
                len(set(first_keys.values()))
                != EXPECTED_ITEM_FACT_COUNT
                or any(
                    key <= 0
                    for key in first_keys.values()
                )
            ):
                raise FactLoadError(
                    "Invalid item surrogate keys."
                )

            print("\nITEM FACT LOAD RESULTS\n")

            print(
                "Source items: "
                f"{first.source_rows:,}"
            )

            print(
                "Inserted item facts: "
                f"{first.inserted_rows:,}"
            )

            print(
                "Existing identical facts: "
                f"{first.existing_rows:,}"
            )

            print(
                "Total item fact rows: "
                f"{first.total_rows:,}"
            )

            print(
                "Total quantity: "
                f"{EXPECTED_QUANTITY_TOTAL:,}"
            )

            print("Item business identifiers: PASS")
            print("Parent-order relationships: PASS")
            print("Shared dimension keys: PASS")
            print("Product key resolution: PASS")
            print("Unknown dimension references: 0")
            print("Exact row-level reconciliation: PASS")
            print("All seven financial fields preserved: PASS")

            print("\nFINANCIAL RECONCILIATION\n")

            for column, actual in totals.items():

                expected = EXPECTED_TOTALS[column]

                difference = abs(actual - expected)

                print(
                    f"{column}: PASS | "
                    f"Actual={actual:.15f} | "
                    f"Absolute difference={difference:.12g}"
                )

            second = load_order_items(
                connection,
                core,
                full_source=True,
            )

            second_keys = read_item_fact_keys(
                connection
            )

            if (
                second.inserted_rows != 0
                or second.existing_rows
                != EXPECTED_ITEM_FACT_COUNT
                or second.total_rows
                != EXPECTED_ITEM_FACT_COUNT
                or first_keys != second_keys
            ):
                raise FactLoadError(
                    "Repeated item fact load failed."
                )

            verify_initial_item_fact(
                connection,
                core,
            )

            print("\nREPEATED LOAD RESULTS\n")

            print(
                "New item facts inserted: "
                f"{second.inserted_rows:,}"
            )

            print(
                "Existing identical facts: "
                f"{second.existing_rows:,}"
            )

            print(
                "Total item fact rows: "
                f"{second.total_rows:,}"
            )

            print("Duplicate item prevention: PASS")
            print("Stable item surrogate keys: PASS")
            print("Repeated reconciliation: PASS")

            print(f"\nBatch ID: {batch_id}")

            print(
                "Order item fact verification successful."
            )

        finally:

            connection.rollback()

    print("Verification transaction rolled back.")


if __name__ == "__main__":

    try:

        verify_actual_item_fact_load()

    except Exception as exc:

        if isinstance(exc, FactLoadError):

            print(
                f"Item fact verification failed: {exc}"
            )

        else:

            print(
                "Item fact verification failed: "
                f"{type(exc).__name__}"
            )

        raise SystemExit(1) from None