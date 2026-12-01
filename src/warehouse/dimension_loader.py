"""Dimension loading and surrogate-key resolution for ShipSense 360."""

from dataclasses import dataclass
from datetime import date, timedelta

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

from src.validation.core_validation import validate_core
from src.warehouse.connection import get_connection


EXPECTED_DIMENSION_COUNTS = {
    "dim_date": 1134,
    "dim_shipping_mode": 5,
    "dim_destination": 3773,
    "dim_customer_segment": 4,
    "dim_product": 119,
    "dim_fulfillment_outcome": 5,
    "dim_order_status": 10,
}


class DimensionLoadError(RuntimeError):
    """Raised when dimension loading or key resolution fails."""


@dataclass(frozen=True)
class DimensionSpec:
    """Physical definition of a warehouse dimension."""

    table: str
    surrogate_key: str
    columns: tuple[str, ...]
    business_key: tuple[str, ...]
    unknown_values: tuple


DIMENSION_SPECS = (
    DimensionSpec(
        table="dim_date",
        surrogate_key="date_key",
        columns=("full_date",),
        business_key=("full_date",),
        unknown_values=(None,),
    ),
    DimensionSpec(
        table="dim_shipping_mode",
        surrogate_key="shipping_mode_key",
        columns=("shipping_mode",),
        business_key=("shipping_mode",),
        unknown_values=("Unknown",),
    ),
    DimensionSpec(
        table="dim_destination",
        surrogate_key="destination_key",
        columns=(
            "market",
            "order_region",
            "order_country",
            "order_state",
            "order_city",
        ),
        business_key=(
            "market",
            "order_region",
            "order_country",
            "order_state",
            "order_city",
        ),
        unknown_values=("Unknown",) * 5,
    ),
    DimensionSpec(
        table="dim_customer_segment",
        surrogate_key="customer_segment_key",
        columns=("customer_segment",),
        business_key=("customer_segment",),
        unknown_values=("Unknown",),
    ),
    DimensionSpec(
        table="dim_product",
        surrogate_key="product_key",
        columns=(
            "product_id",
            "product_name",
            "category_id",
            "category_name",
            "department_id",
            "department_name",
        ),
        business_key=("product_id",),
        unknown_values=(
            None,
            "Unknown",
            None,
            "Unknown",
            None,
            "Unknown",
        ),
    ),
    DimensionSpec(
        table="dim_fulfillment_outcome",
        surrogate_key="fulfillment_outcome_key",
        columns=("delivery_status_source",),
        business_key=("delivery_status_source",),
        unknown_values=("Unknown",),
    ),
    DimensionSpec(
        table="dim_order_status",
        surrogate_key="order_status_key",
        columns=("order_status_source",),
        business_key=("order_status_source",),
        unknown_values=("Unknown",),
    ),
)


DimensionLookups = dict[str, dict[tuple, int]]


@dataclass(frozen=True)
class DimensionLoadResult:
    """Verified dimension counts and known-member lookup maps."""

    counts: dict[str, int]
    input_counts: dict[str, int]
    lookups: DimensionLookups


def business_key_from_row(
    spec: DimensionSpec,
    row: tuple,
) -> tuple:
    """Extract a business key from a dimension attribute tuple."""

    return tuple(
        row[spec.columns.index(column)]
        for column in spec.business_key
    )


def build_date_rows(
    orders: pd.DataFrame,
    existing_date_bounds: tuple[date, date] | None = None,
) -> list[tuple]:
    """Generate a continuous calendar covering both timestamp roles."""

    if orders.empty:
        raise DimensionLoadError(
            "Cannot generate a calendar from an empty order dataset."
        )

    timestamps = orders[
        ["order_datetime", "shipping_datetime"]
    ]

    if timestamps.isna().any().any():
        raise DimensionLoadError(
            "Missing timestamps prevent calendar generation."
        )

    start_date = min(
        orders["order_datetime"].min(),
        orders["shipping_datetime"].min(),
    ).date()

    end_date = max(
        orders["order_datetime"].max(),
        orders["shipping_datetime"].max(),
    ).date()

    # Extend an existing calendar without introducing date gaps.

    if existing_date_bounds is not None:

        existing_start, existing_end = existing_date_bounds

        start_date = min(start_date, existing_start)
        end_date = max(end_date, existing_end)

    return [
        (start_date + timedelta(days=offset),)
        for offset in range(
            (end_date - start_date).days + 1
        )
    ]


def extract_distinct_rows(
    frame: pd.DataFrame,
    spec: DimensionSpec,
) -> list[tuple]:
    """Extract distinct dimension attributes from a core dataset."""

    selected = frame[list(spec.columns)]

    if selected.isna().any().any():
        raise DimensionLoadError(
            f"{spec.table}: missing dimension attributes."
        )

    distinct = (
        selected
        .drop_duplicates()
        .sort_values(list(spec.columns))
    )

    rows = []

    seen_keys = set()

    reserved_key = business_key_from_row(
        spec,
        spec.unknown_values,
    )

    for row in distinct.itertuples(
        index=False,
        name=None,
    ):

        # Convert numeric source identifiers to Python integers.

        row = tuple(
            int(value)
            if column in (
                "product_id",
                "category_id",
                "department_id",
            )
            else value
            for column, value in zip(
                spec.columns,
                row,
            )
        )

        if any(
            isinstance(value, str)
            and not value.strip()
            for value in row
        ):
            raise DimensionLoadError(
                f"{spec.table}: blank dimension attributes."
            )

        key = business_key_from_row(spec, row)

        if key == reserved_key:
            raise DimensionLoadError(
                f"{spec.table}: reserved unknown business key detected."
            )

        if key in seen_keys:
            raise DimensionLoadError(
                f"{spec.table}: conflicting business-key attributes."
            )

        seen_keys.add(key)

        rows.append(row)

    return rows


def build_dimension_rows(
    core: CoreDatasets,
    existing_date_bounds: tuple[date, date] | None = None,
) -> dict[str, list[tuple]]:
    """Build dimension records from the validated core datasets."""

    dimension_rows = {}

    for spec in DIMENSION_SPECS:

        if spec.table == "dim_date":

            dimension_rows[spec.table] = build_date_rows(
                core.orders,
                existing_date_bounds,
            )

        else:

            source = (
                core.order_items
                if spec.table == "dim_product"
                else core.orders
            )

            dimension_rows[spec.table] = (
                extract_distinct_rows(
                    source,
                    spec,
                )
            )

    return dimension_rows


def read_dimension_state(
    connection: Connection,
) -> dict[str, dict[tuple, tuple]]:
    """Read known dimension members and verify reserved unknown rows."""

    state = {}

    with connection.cursor() as cursor:

        for spec in DIMENSION_SPECS:

            selected_columns = (
                spec.surrogate_key,
                *spec.columns,
            )

            query = sql.SQL(
                "SELECT {} FROM {}"
            ).format(
                sql.SQL(", ").join(
                    sql.Identifier(column)
                    for column in selected_columns
                ),
                sql.Identifier(
                    "warehouse",
                    spec.table,
                ),
            )

            cursor.execute(query)

            known_members = {}
            unknown_count = 0

            for record in cursor.fetchall():

                surrogate_key = record[0]
                attributes = tuple(record[1:])

                if surrogate_key == 0:

                    unknown_count += 1

                    if attributes != spec.unknown_values:
                        raise DimensionLoadError(
                            f"{spec.table}: invalid unknown member."
                        )

                    continue

                if surrogate_key < 0:
                    raise DimensionLoadError(
                        f"{spec.table}: negative surrogate key."
                    )

                key = business_key_from_row(
                    spec,
                    attributes,
                )

                if (
                    any(value is None for value in key)
                    or key == business_key_from_row(
                        spec,
                        spec.unknown_values,
                    )
                ):
                    raise DimensionLoadError(
                        f"{spec.table}: invalid known business key."
                    )

                if key in known_members:
                    raise DimensionLoadError(
                        f"{spec.table}: duplicate business key."
                    )

                known_members[key] = (
                    surrogate_key,
                    *attributes,
                )

            if unknown_count != 1:
                raise DimensionLoadError(
                    f"{spec.table}: expected exactly one unknown member."
                )

            state[spec.table] = known_members

    return state


def upsert_dimension(
    connection: Connection,
    spec: DimensionSpec,
    rows: list[tuple],
) -> None:
    """Insert known members and apply Type 1 attribute updates."""

    if not rows:
        return

    column_identifiers = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in spec.columns
    )

    business_key_identifiers = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in spec.business_key
    )

    placeholders = sql.SQL(", ").join(
        sql.Placeholder()
        for _ in spec.columns
    )

    update_columns = tuple(
        column
        for column in spec.columns
        if column not in spec.business_key
    )

    if update_columns:

        assignments = sql.SQL(", ").join(
            sql.SQL("{} = {}").format(
                sql.Identifier(column),
                sql.Identifier("excluded", column),
            )
            for column in update_columns
        )

        existing_values = sql.SQL(", ").join(
            sql.Identifier("d", column)
            for column in update_columns
        )

        incoming_values = sql.SQL(", ").join(
            sql.Identifier("excluded", column)
            for column in update_columns
        )

        conflict_action = sql.SQL(
            """
            DO UPDATE SET {}
            WHERE {} > 0
              AND ROW({}) IS DISTINCT FROM ROW({})
            """
        ).format(
            assignments,
            sql.Identifier("d", spec.surrogate_key),
            existing_values,
            incoming_values,
        )

    else:

        conflict_action = sql.SQL("DO NOTHING")

    query = sql.SQL(
        """
        INSERT INTO {} AS d ({})
        VALUES ({})
        ON CONFLICT ({}) {}
        """
    ).format(
        sql.Identifier("warehouse", spec.table),
        column_identifiers,
        placeholders,
        business_key_identifiers,
        conflict_action,
    )

    with connection.cursor() as cursor:

        cursor.executemany(
            query,
            rows,
        )


def verify_calendar_attributes(
    connection: Connection,
) -> None:
    """Verify generated calendar attributes independently in Python."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                date_key,
                full_date,
                calendar_year,
                calendar_quarter,
                calendar_month,
                day_of_month,
                iso_day_of_week,
                is_weekend
            FROM warehouse.dim_date
            ORDER BY full_date NULLS FIRST;
            """
        )

        previous_date = None

        for record in cursor.fetchall():

            surrogate_key = record[0]
            full_date = record[1]

            actual = tuple(record[2:])

            if surrogate_key == 0:

                if (
                    full_date is not None
                    or actual != (None,) * 6
                ):
                    raise DimensionLoadError(
                        "Unknown calendar attributes are invalid."
                    )

                continue

            expected = (
                full_date.year,
                (full_date.month - 1) // 3 + 1,
                full_date.month,
                full_date.day,
                full_date.isoweekday(),
                full_date.isoweekday() in (6, 7),
            )

            if actual != expected:
                raise DimensionLoadError(
                    "Generated calendar attributes do not match."
                )

            if (
                previous_date is not None
                and full_date - previous_date
                != timedelta(days=1)
            ):
                raise DimensionLoadError(
                    "Date dimension contains calendar gaps."
                )

            previous_date = full_date


def build_lookup_maps(
    state: dict[str, dict[tuple, tuple]],
) -> DimensionLookups:
    """Build positive surrogate-key maps from known members."""

    return {
        table: {
            key: int(record[0])
            for key, record in members.items()
        }
        for table, members in state.items()
    }


def get_dimension_lookups(
    connection: Connection,
) -> DimensionLookups:
    """Read current known-member lookup maps from PostgreSQL."""

    return build_lookup_maps(
        read_dimension_state(connection)
    )


def resolve_dimension_key(
    lookups: DimensionLookups,
    table: str,
    *business_key,
) -> int:
    """Resolve a business key without silently using the unknown key."""

    surrogate_key = lookups.get(
        table,
        {},
    ).get(tuple(business_key))

    if surrogate_key is None or surrogate_key <= 0:
        raise DimensionLoadError(
            f"{table}: unresolved dimension business key."
        )

    return surrogate_key


def load_dimensions(
    connection: Connection,
    core: CoreDatasets,
    full_source: bool = False,
) -> DimensionLoadResult:
    """Validate, load and reconcile all seven dimensions.

    Commit and rollback remain the caller's responsibility.
    """

    if connection.autocommit:
        raise DimensionLoadError(
            "Dimension loading requires an explicit transaction."
        )

    validate_core(
        core,
        full_source=full_source,
    )

    before = read_dimension_state(connection)

    existing_dates = [
        key[0]
        for key in before["dim_date"]
    ]

    existing_date_bounds = (
        (min(existing_dates), max(existing_dates))
        if existing_dates
        else None
    )

    dimension_rows = build_dimension_rows(
        core,
        existing_date_bounds,
    )

    for spec in DIMENSION_SPECS:

        upsert_dimension(
            connection,
            spec,
            dimension_rows[spec.table],
        )

    after = read_dimension_state(connection)

    # Verify every incoming member and descriptive attribute.

    for spec in DIMENSION_SPECS:

        table = spec.table

        for row in dimension_rows[table]:

            key = business_key_from_row(spec, row)

            stored = after[table].get(key)

            if stored is None:
                raise DimensionLoadError(
                    f"{table}: missing dimension member."
                )

            if tuple(stored[1:]) != row:
                raise DimensionLoadError(
                    f"{table}: dimension attribute mismatch."
                )

        # Existing surrogate keys must never change.

        for key, old_record in before[table].items():

            new_record = after[table].get(key)

            if (
                new_record is None
                or new_record[0] != old_record[0]
            ):
                raise DimensionLoadError(
                    f"{table}: existing surrogate key changed."
                )

    verify_calendar_attributes(connection)

    counts = {
        table: len(members) + 1
        for table, members in after.items()
    }

    if full_source:

        if counts != EXPECTED_DIMENSION_COUNTS:
            raise DimensionLoadError(
                "Initial dimension counts differ from the baselines."
            )

        # Reject unexpected historical members in the initial load.

        for spec in DIMENSION_SPECS:

            expected_keys = {
                business_key_from_row(spec, row)
                for row in dimension_rows[spec.table]
            }

            if set(after[spec.table]) != expected_keys:
                raise DimensionLoadError(
                    f"{spec.table}: unexpected business keys."
                )

    return DimensionLoadResult(
        counts=counts,
        input_counts={
            table: len(rows)
            for table, rows in dimension_rows.items()
        },
        lookups=build_lookup_maps(after),
    )


def verify_actual_dimension_load() -> None:
    """Verify full dimension loading without committing test records."""

    metadata = inspect_source()

    with get_connection() as connection:

        try:

            initial_state = read_dimension_state(
                connection
            )

            if any(initial_state.values()):
                raise DimensionLoadError(
                    "Initial verification expects unknown-only dimensions."
                )

            batch_id = create_batch(
                connection,
                metadata,
            )

            load_staging(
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

            reconcile_core_references(core)

            print("Exact Phase 2 reconciliation: PASS")

            first = load_dimensions(
                connection,
                core,
                full_source=True,
            )

            print("Core data quality gate: PASS")

            first_state = read_dimension_state(
                connection
            )

            print("\nDIMENSION LOAD RESULTS\n")

            for table, total in first.counts.items():

                print(
                    f"{table}: "
                    f"known={total - 1:,}, "
                    f"unknown=1, "
                    f"total={total:,}"
                )

            print(
                "\nTotal dimension rows: "
                f"{sum(first.counts.values()):,}"
            )

            print("Dimension business keys: PASS")
            print("Dimension attribute reconciliation: PASS")
            print("Unknown member preservation: PASS")
            print("Generated calendar attributes: PASS")

            print(
                "Dimension lookup members: "
                f"{sum(len(m) for m in first.lookups.values()):,}"
            )

            # Repeat the same load within the same transaction.

            second = load_dimensions(
                connection,
                core,
                full_source=True,
            )

            second_state = read_dimension_state(
                connection
            )

            if (
                first_state != second_state
                or first.lookups != second.lookups
                or first.counts != second.counts
            ):
                raise DimensionLoadError(
                    "Dimension repeatability verification failed."
                )

            print("Repeated dimension loading: PASS")
            print("Stable surrogate keys: PASS")
            print("Duplicate dimension prevention: PASS")

            print(f"\nBatch ID: {batch_id}")

            print(
                "Dimension loading verification successful."
            )

        finally:

            connection.rollback()

    print("Verification transaction rolled back.")


if __name__ == "__main__":

    try:

        verify_actual_dimension_load()

    except Exception as exc:

        # Avoid exposing raw record values in database errors.

        if isinstance(exc, DimensionLoadError):

            print(f"Dimension verification failed: {exc}")

        else:

            print(
                "Dimension verification failed: "
                f"{type(exc).__name__}"
            )

        raise SystemExit(1) from None