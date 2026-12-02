"""Read-only warehouse data extraction for ShipSense 360 EDA."""

from collections.abc import Iterator
from contextlib import closing, contextmanager

import pandas as pd
from psycopg import Connection

from config.etl_config import EXPECTED_DATABASE
from src.warehouse.connection import get_connection


FETCH_BATCH_SIZE = 10_000

LOGISTICS_VIEW = "mart.vw_logistics_order_base"
COMMERCIAL_VIEW = "mart.vw_commercial_item_base"


# Shared dimensions and reporting attributes used across both marts.
SHARED_COLUMNS = (
    "order_date_key",
    "shipping_date_key",
    "order_date",
    "shipping_date",
    "order_month_start",
    "shipping_month_start",
    "order_year",
    "shipping_mode_key",
    "shipping_mode",
    "destination_key",
    "market",
    "order_region",
    "order_country",
    "customer_segment_key",
    "customer_segment",
    "fulfillment_outcome_key",
    "delivery_status_source",
    "order_status_key",
    "order_status_source",
)


# One row per unique order.
LOGISTICS_COLUMNS = (
    "order_id",
    *SHARED_COLUMNS,
    "order_count",
    "actual_shipping_calendar_days",
    "scheduled_shipping_days",
    "shipping_days_difference",
    "late_delivery_risk_source",
    "is_shipping_cancelled",
    "eligibility_status",
    "eligible_order_count",
    "late_order_count",
    "on_schedule_order_count",
    "early_order_count",
    "cancelled_order_count",
    "consistent_cancelled_order_count",
    "unknown_outcome_order_count",
    "conflicting_outcome_order_count",
    "eligible_actual_shipping_days",
    "eligible_scheduled_shipping_days",
    "eligible_shipping_days_difference",
)


# One row per unique order item.
COMMERCIAL_COLUMNS = (
    "order_item_id",
    "order_id",
    *SHARED_COLUMNS,
    "product_key",
    "product_id",
    "product_name",
    "category_id",
    "category_name",
    "department_id",
    "department_name",
    "item_count",
    "quantity",
    "recorded_unit_price",
    "recorded_line_sales",
    "recorded_discount_amount",
    "recorded_net_amount",
    "recorded_item_profit",
    "reported_discount_rate",
    "reported_profit_ratio",
)


def _build_select(
    view_name: str,
    columns: tuple[str, ...],
) -> str:
    """Build an explicit SELECT from internal trusted identifiers."""

    selected_columns = ",\n    ".join(columns)

    return (
        f"SELECT\n    {selected_columns}\n"
        f"FROM {view_name};"
    )


LOGISTICS_QUERY = _build_select(
    LOGISTICS_VIEW,
    LOGISTICS_COLUMNS,
)

COMMERCIAL_QUERY = _build_select(
    COMMERCIAL_VIEW,
    COMMERCIAL_COLUMNS,
)


def _verify_transaction(connection: Connection) -> None:
    """Require the expected database and analytical transaction mode."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                current_database(),
                current_setting('transaction_read_only'),
                current_setting('transaction_isolation');
            """
        )

        result = cursor.fetchone()

    expected = (
        EXPECTED_DATABASE,
        "on",
        "repeatable read",
    )

    if result != expected:
        raise RuntimeError(
            "EDA requires the expected database and a "
            "read-only repeatable-read transaction."
        )


@contextmanager
def read_only_connection() -> Iterator[Connection]:
    """Open a guarded analytical connection and always clean it up."""

    with closing(get_connection()) as connection:

        try:
            with connection.cursor() as cursor:

                # Configure the transaction before reading analytical data.
                cursor.execute(
                    """
                    SET TRANSACTION
                        ISOLATION LEVEL REPEATABLE READ,
                        READ ONLY;
                    """
                )

                # Apply transaction-local safeguards.
                cursor.execute(
                    "SET LOCAL statement_timeout = '120s';"
                )

                cursor.execute(
                    "SET LOCAL lock_timeout = '5s';"
                )

                cursor.execute(
                    """
                    SET LOCAL application_name =
                        'shipsense360_eda';
                    """
                )

            _verify_transaction(connection)

            yield connection

        finally:
            # EDA does not commit database changes.
            connection.rollback()


def _read_dataframe(
    connection: Connection,
    query: str,
    expected_columns: tuple[str, ...],
) -> pd.DataFrame:
    """Read a trusted analytical query in bounded Python batches."""

    chunks: list[pd.DataFrame] = []

    with connection.cursor() as cursor:

        cursor.execute(query)

        if cursor.description is None:
            raise RuntimeError(
                "Extraction query returned no column metadata."
            )

        actual_columns = tuple(
            column.name
            for column in cursor.description
        )

        if actual_columns != expected_columns:
            raise RuntimeError(
                "Extracted columns do not match the expected schema."
            )

        while True:

            rows = cursor.fetchmany(FETCH_BATCH_SIZE)

            if not rows:
                break

            chunk = pd.DataFrame.from_records(
                rows,
                columns=actual_columns,
            )

            chunks.append(chunk)

    if not chunks:
        return pd.DataFrame(columns=expected_columns)

    if len(chunks) == 1:
        return chunks[0]

    return pd.concat(
        chunks,
        ignore_index=True,
    )


def extract_marts(
    connection: Connection,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract separate order-grain and item-grain DataFrames."""

    _verify_transaction(connection)

    logistics_df = _read_dataframe(
        connection,
        LOGISTICS_QUERY,
        LOGISTICS_COLUMNS,
    )

    commercial_df = _read_dataframe(
        connection,
        COMMERCIAL_QUERY,
        COMMERCIAL_COLUMNS,
    )

    return logistics_df, commercial_df


def load_eda_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract both marts from one consistent database snapshot."""

    with read_only_connection() as connection:

        return extract_marts(connection)
