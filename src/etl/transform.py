"""Reusable core data transformations for ShipSense 360."""

import csv
import io
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from psycopg import Connection

from config.etl_config import (
    PROCESSED_DIR,
    ConfigurationError,
)

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    DEFAULT_CSV_CHUNK_SIZE,
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
)

from src.etl.batch_manager import create_batch
from src.ingestion.extract import inspect_source
from src.ingestion.staging_loader import load_staging
from src.warehouse.connection import get_connection


DATE_FORMAT = "%m/%d/%Y %H:%M"

EXPECTED_ORDER_COUNT = 65_752
EXPECTED_ITEM_COUNT = 180_519


ORDER_COLUMN_MAPPING = {
    "Order Id": "order_id",
    "Order Customer Id": "customer_id",
    "Days for shipping (real)": "actual_shipping_calendar_days",
    "Days for shipment (scheduled)": "scheduled_shipping_days",
    "Shipping Mode": "shipping_mode",
    "Delivery Status": "delivery_status_source",
    "Late_delivery_risk": "late_delivery_risk_source",
    "Order Status": "order_status_source",
    "Customer Segment": "customer_segment",
    "Market": "market",
    "Order Region": "order_region",
    "Order Country": "order_country",
    "Order State": "order_state",
    "Order City": "order_city",
}


ITEM_COLUMN_MAPPING = {
    "Order Item Id": "order_item_id",
    "Order Id": "order_id",
    "Product Card Id": "product_id",
    "Category Id": "category_id",
    "Department Id": "department_id",
    "Product Name": "product_name",
    "Category Name": "category_name",
    "Department Name": "department_name",
    "Order Item Quantity": "quantity",
    "Order Item Product Price": "recorded_unit_price",
    "Sales": "recorded_line_sales",
    "Order Item Discount": "recorded_discount_amount",
    "Order Item Discount Rate": "reported_discount_rate",
    "Order Item Total": "recorded_net_amount",
    "Order Profit Per Order": "recorded_item_profit",
    "Order Item Profit Ratio": "reported_profit_ratio",
}


DATE_COLUMN_MAPPING = {
    "order date (DateOrders)": "order_datetime",
    "shipping date (DateOrders)": "shipping_datetime",
}


TRIM_SOURCE_COLUMNS = (
    "Shipping Mode",
    "Delivery Status",
    "Order Status",
    "Customer Segment",
    "Market",
    "Order Region",
    "Order Country",
    "Order State",
    "Order City",
    "Category Name",
    "Department Name",
)


INTEGER_SOURCE_COLUMNS = (
    "Order Id",
    "Order Customer Id",
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Late_delivery_risk",
    "Order Item Id",
    "Product Card Id",
    "Category Id",
    "Department Id",
    "Order Item Quantity",
)


FINANCIAL_SOURCE_COLUMNS = (
    "Order Item Product Price",
    "Sales",
    "Order Item Discount",
    "Order Item Discount Rate",
    "Order Item Total",
    "Order Profit Per Order",
    "Order Item Profit Ratio",
)


SOURCE_DTYPES = {
    column: "string"
    for column in APPROVED_SOURCE_COLUMNS
}

SOURCE_DTYPES.update({
    column: "int64"
    for column in INTEGER_SOURCE_COLUMNS
})

SOURCE_DTYPES.update({
    column: "float64"
    for column in FINANCIAL_SOURCE_COLUMNS
})


ORDER_CORE_COLUMNS = (
    *ORDER_COLUMN_MAPPING.values(),
    *DATE_COLUMN_MAPPING.values(),
    "is_shipping_cancelled",
    "shipping_days_difference",
)


ITEM_CORE_COLUMNS = tuple(
    ITEM_COLUMN_MAPPING.values()
)


class TransformationError(ValueError):
    """Raised when core transformations cannot be completed."""


class ReferenceReconciliationError(RuntimeError):
    """Raised when generated data differs from Phase 2 references."""


@dataclass(frozen=True)
class CoreDatasets:
    """Validated order-level and item-level transformation outputs."""

    orders: pd.DataFrame
    order_items: pd.DataFrame
    source_row_count: int


def iter_staged_payload_chunks(
    connection: Connection,
    batch_id: int,
    chunk_size: int = DEFAULT_CSV_CHUNK_SIZE,
) -> Iterator[list[dict[str, str]]]:
    """Read staged records in source order using a server-side cursor."""

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    expected_keys = set(APPROVED_SOURCE_COLUMNS)
    expected_row_number = 1

    with connection.cursor(
        name="shipsense_core_reader"
    ) as cursor:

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

        while True:

            records = cursor.fetchmany(chunk_size)

            if not records:
                break

            payloads = []

            for row_number, payload in records:

                if row_number != expected_row_number:
                    raise TransformationError(
                        "Staging row numbering is inconsistent."
                    )

                if (
                    not isinstance(payload, dict)
                    or set(payload) != expected_keys
                ):
                    raise TransformationError(
                        "Staged payload contains invalid fields."
                    )

                if not all(
                    isinstance(value, str)
                    for value in payload.values()
                ):
                    raise TransformationError(
                        "Staged source values must be strings."
                    )

                payloads.append(payload)

                expected_row_number += 1

            yield payloads


def parse_payload_chunk(
    payloads: list[dict[str, str]],
) -> pd.DataFrame:
    """Reproduce Phase 2 numerical parsing from staged text values."""

    expected_keys = set(APPROVED_SOURCE_COLUMNS)

    with io.StringIO(newline="") as buffer:

        writer = csv.writer(buffer)

        writer.writerow(APPROVED_SOURCE_COLUMNS)

        for payload in payloads:

            if set(payload) != expected_keys:
                raise TransformationError(
                    "Payload does not match the source allowlist."
                )

            if not all(
                isinstance(value, str)
                for value in payload.values()
            ):
                raise TransformationError(
                    "Source values must be strings."
                )

            writer.writerow([
                payload[column]
                for column in APPROVED_SOURCE_COLUMNS
            ])

        buffer.seek(0)

        try:

            frame = pd.read_csv(
                buffer,
                dtype=SOURCE_DTYPES,
                engine="c",
            )

        except (ValueError, TypeError, OverflowError):
            raise TransformationError(
                "Source data type conversion failed."
            ) from None

    if len(frame) != len(payloads):
        raise TransformationError(
            "Source row count changed during parsing."
        )

    if frame.isna().any().any():

        missing_columns = frame.columns[
            frame.isna().any()
        ].tolist()

        raise TransformationError(
            "Missing core source values in: "
            + ", ".join(missing_columns)
        )

    financial_values = frame[
        list(FINANCIAL_SOURCE_COLUMNS)
    ].to_numpy(dtype="float64")

    if not np.isfinite(financial_values).all():
        raise TransformationError(
            "Non-finite financial values detected."
        )

    return frame


def clean_categorical_fields(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Apply only the validated Phase 2 whitespace rules."""

    for column in TRIM_SOURCE_COLUMNS:

        frame[column] = (
            frame[column]
            .astype("string")
            .str.strip()
        )

    return frame


def transform_core(
    payload_chunks: Iterable[list[dict[str, str]]],
) -> CoreDatasets:
    """Generate reusable order and item datasets from source chunks."""

    order_parts = []
    item_parts = []

    source_row_count = 0

    order_source_fields = [
        *ORDER_COLUMN_MAPPING,
        *DATE_COLUMN_MAPPING,
    ]

    order_rename_mapping = {
        **ORDER_COLUMN_MAPPING,
        **DATE_COLUMN_MAPPING,
    }

    for payloads in payload_chunks:

        if not payloads:
            continue

        frame = parse_payload_chunk(payloads)

        frame = clean_categorical_fields(frame)

        source_row_count += len(frame)

        # Reduce repeated order attributes within each chunk.
        order_part = (
            frame[order_source_fields]
            .drop_duplicates()
            .rename(columns=order_rename_mapping)
        )

        order_parts.append(order_part)

        # Preserve every valid item-level record.
        item_part = (
            frame[list(ITEM_COLUMN_MAPPING)]
            .rename(columns=ITEM_COLUMN_MAPPING)
        )

        item_part["product_name"] = (
            item_part["product_name"].astype("string")
        )

        item_parts.append(item_part)

    if source_row_count == 0:
        raise TransformationError(
            "No source records were available."
        )

    # Consolidate orders across all chunks.
    orders = (
        pd.concat(
            order_parts,
            ignore_index=True,
        )
        .drop_duplicates()
        .reset_index(drop=True)
    )

    order_parts.clear()

    if not orders["order_id"].is_unique:
        raise TransformationError(
            "Conflicting order-level attributes or timestamps detected."
        )

    # Parse timestamps only after order-level consistency checks.
    for column in DATE_COLUMN_MAPPING.values():

        orders[column] = pd.to_datetime(
            orders[column],
            format=DATE_FORMAT,
            errors="coerce",
        ).astype("datetime64[us]")

        if orders[column].isna().any():
            raise TransformationError(
                f"Invalid timestamps in {column}."
            )

    orders["is_shipping_cancelled"] = (
        orders["delivery_status_source"]
        .eq("Shipping canceled")
        .astype("bool[pyarrow]")
    )

    orders["shipping_days_difference"] = (
        orders["actual_shipping_calendar_days"]
        - orders["scheduled_shipping_days"]
    )

    order_items = pd.concat(
        item_parts,
        ignore_index=True,
    )

    item_parts.clear()

    if not order_items["order_item_id"].is_unique:
        raise TransformationError(
            "Duplicate order-item identifiers detected."
        )

    if not order_items["order_id"].isin(
        orders["order_id"]
    ).all():
        raise TransformationError(
            "Orphan order-item records detected."
        )

    if len(order_items) != source_row_count:
        raise TransformationError(
            "Item-level row count changed during transformation."
        )

    orders = orders[list(ORDER_CORE_COLUMNS)]

    order_items = order_items[
        list(ITEM_CORE_COLUMNS)
    ]

    if (
        orders.isna().any().any()
        or order_items.isna().any().any()
    ):
        raise TransformationError(
            "Generated core datasets contain missing values."
        )

    return CoreDatasets(
        orders=orders,
        order_items=order_items,
        source_row_count=source_row_count,
    )


def transform_staged_batch(
    connection: Connection,
    batch_id: int,
    chunk_size: int = DEFAULT_CSV_CHUNK_SIZE,
) -> CoreDatasets:
    """Transform an existing PostgreSQL staging batch."""

    return transform_core(
        iter_staged_payload_chunks(
            connection=connection,
            batch_id=batch_id,
            chunk_size=chunk_size,
        )
    )


def reconcile_core_references(
    core: CoreDatasets,
    reference_dir: Path = PROCESSED_DIR,
) -> None:
    """Compare generated core datasets with Phase 2 Parquet references."""

    reference_dir = Path(reference_dir)

    datasets = (
        ("orders_core", core.orders),
        ("order_items_core", core.order_items),
    )

    for table_name, actual in datasets:

        reference_path = (
            reference_dir / f"{table_name}.parquet"
        )

        expected = pd.read_parquet(
            reference_path,
            engine="pyarrow",
        )

        if actual.shape != expected.shape:
            raise ReferenceReconciliationError(
                f"{table_name}: dataset shape differs."
            )

        if list(actual.columns) != list(expected.columns):
            raise ReferenceReconciliationError(
                f"{table_name}: column names or order differ."
            )

        # Compare all values and types without rounding floats.
        try:

            pd.testing.assert_frame_equal(
                actual.reset_index(drop=True),
                expected.reset_index(drop=True),
                check_dtype=True,
                check_exact=True,
                check_like=False,
            )

        except AssertionError:

            differing_columns = []

            for column in actual.columns:

                try:

                    pd.testing.assert_series_equal(
                        actual[column].reset_index(drop=True),
                        expected[column].reset_index(drop=True),
                        check_dtype=True,
                        check_exact=True,
                    )

                except AssertionError:

                    differing_columns.append(column)

            raise ReferenceReconciliationError(
                f"{table_name}: exact reference comparison failed. "
                "Differing columns: "
                + ", ".join(differing_columns)
            ) from None


def verify_actual_transformation() -> None:
    """Stage, transform, reconcile and roll back the actual dataset."""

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
            print(f"Batch ID: {batch_id}")

            core = transform_staged_batch(
                connection,
                batch_id,
            )

            print(
                "Source records transformed: "
                f"{core.source_row_count:,}"
            )

            print(
                "Orders core: "
                f"{len(core.orders):,} rows, "
                f"{core.orders.shape[1]} columns"
            )

            print(
                "Order items core: "
                f"{len(core.order_items):,} rows, "
                f"{core.order_items.shape[1]} columns"
            )

            if (
                core.source_row_count
                != staging_result.staged_row_count
            ):
                raise TransformationError(
                    "Staging-to-transformation row count mismatch."
                )

            if len(core.orders) != EXPECTED_ORDER_COUNT:
                raise TransformationError(
                    "Unexpected order-level row count."
                )

            if len(core.order_items) != EXPECTED_ITEM_COUNT:
                raise TransformationError(
                    "Unexpected item-level row count."
                )

            print("Core record counts: PASS")
            print("Order and item identifiers: PASS")
            print("Parent-order relationships: PASS")
            print("Core missing-value validation: PASS")
            print("Finite financial values: PASS")

            reconcile_core_references(core)

            print("Orders reference reconciliation: PASS")
            print("Items reference reconciliation: PASS")
            print("Exact values and data types: PASS")

            print("Core transformation verification successful.")

        finally:

            connection.rollback()

    print("Verification transaction rolled back.")
    print("Existing Phase 2 reference files were not overwritten.")


if __name__ == "__main__":

    try:

        verify_actual_transformation()

    except (
        ConfigurationError,
        TransformationError,
        ReferenceReconciliationError,
    ) as exc:

        print(f"Transformation verification failed: {exc}")

        raise SystemExit(1) from None

    except Exception as exc:

        print(
            "Transformation verification failed: "
            f"{type(exc).__name__}"
        )

        raise SystemExit(1) from None