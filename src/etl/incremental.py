"""Historical incremental-load simulation for ShipSense 360."""

import csv

from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from psycopg import Connection

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    EXPECTED_SOURCE_COLUMN_COUNT,
    SOURCE_ENCODING,
)

from src.etl.batch_manager import (
    create_batch,
    find_successful_batch,
    mark_batch_succeeded,
)

from src.etl.pipeline import (
    acquire_pipeline_lock,
    ensure_no_unfinished_batches,
)

from src.etl.transform import (
    CoreDatasets,
    transform_staged_batch,
)

from src.ingestion.extract import (
    SourceMetadata,
    inspect_source,
)

from src.ingestion.staging_loader import load_staging

from src.validation.core_validation import validate_core

from src.validation.reconciliation import (
    verify_audit_metadata,
    verify_source_to_staging,
)

from src.warehouse.dimension_loader import load_dimensions

from src.warehouse.fact_loader import load_order_fulfillment

from src.warehouse.item_fact_loader import load_order_items


BATCH_LABELS = (
    "2015",
    "2016",
    "2017_2018",
)

TEST_DATABASE_PREFIX = "shipsense360_etl_test_"


class IncrementalError(RuntimeError):
    """Raised when historical incremental loading is unsafe."""


@dataclass(frozen=True)
class HistoricalBatch:
    """Metadata for one historical source partition."""

    label: str
    metadata: SourceMetadata
    row_count: int


@dataclass(frozen=True)
class IncrementalResult:
    """Result of a historical batch execution."""

    label: str
    batch_id: int
    status: str

    source_rows: int = 0
    inserted_orders: int = 0
    inserted_items: int = 0

    cumulative_orders: int = 0
    cumulative_items: int = 0
    dimension_rows: int = 0


def period_for_year(year: int) -> str:
    """Assign an order year to its historical batch."""

    if year == 2015:
        return "2015"

    if year == 2016:
        return "2016"

    if year in (2017, 2018):
        return "2017_2018"

    raise IncrementalError(
        "Order year is outside the simulation period."
    )


def create_historical_batches(
    metadata: SourceMetadata,
    output_dir: Path,
    expected_rows: int,
) -> list[HistoricalBatch]:
    """Create chronological, privacy-filtered CSV partitions."""

    if inspect_source(metadata.file_path) != metadata:
        raise IncrementalError(
            "Original source metadata has changed."
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths = {
        label: output_dir / f"dataco_{label}.csv"
        for label in BATCH_LABELS
    }

    counts = {
        label: 0
        for label in BATCH_LABELS
    }

    order_periods = {}

    approved = set(APPROVED_SOURCE_COLUMNS)

    with ExitStack() as stack:

        source = stack.enter_context(
            metadata.file_path.open(
                "r",
                encoding=SOURCE_ENCODING,
                newline="",
            )
        )

        reader = csv.DictReader(
            source,
            strict=True,
        )

        headers = reader.fieldnames

        if (
            headers is None
            or len(headers) != EXPECTED_SOURCE_COLUMN_COUNT
            or len(headers) != len(set(headers))
            or not approved.issubset(headers)
        ):
            raise IncrementalError(
                "Unexpected source header."
            )

        writers = {}

        for label, path in paths.items():

            target = stack.enter_context(
                path.open(
                    "x",
                    encoding=SOURCE_ENCODING,
                    newline="",
                )
            )

            writer = csv.DictWriter(
                target,
                fieldnames=headers,
            )

            writer.writeheader()

            writers[label] = writer

        for record in reader:

            if (
                None in record
                or any(
                    value is None
                    for value in record.values()
                )
            ):
                raise IncrementalError(
                    "Invalid source record width."
                )

            try:

                order_id = int(record["Order Id"])

                order_datetime = datetime.strptime(
                    record["order date (DateOrders)"],
                    "%m/%d/%Y %H:%M",
                )

            except (ValueError, TypeError):

                raise IncrementalError(
                    "Invalid source order ID or timestamp."
                ) from None

            label = period_for_year(
                order_datetime.year
            )

            existing_period = order_periods.setdefault(
                order_id,
                label,
            )

            if existing_period != label:
                raise IncrementalError(
                    "An order spans multiple historical batches."
                )

            # Preserve approved raw values exactly.
            # Excluded columns retain their headers but no values.

            filtered_record = {
                column: (
                    record[column]
                    if column in approved
                    else ""
                )
                for column in headers
            }

            writers[label].writerow(
                filtered_record
            )

            counts[label] += 1

    if sum(counts.values()) != expected_rows:
        raise IncrementalError(
            "Historical batch row counts do not reconcile."
        )

    if any(count == 0 for count in counts.values()):
        raise IncrementalError(
            "An expected historical batch is empty."
        )

    if inspect_source(metadata.file_path) != metadata:
        raise IncrementalError(
            "Original source changed during partitioning."
        )

    batches = [
        HistoricalBatch(
            label=label,
            metadata=inspect_source(paths[label]),
            row_count=counts[label],
        )
        for label in BATCH_LABELS
    ]

    if len({
        batch.metadata.sha256
        for batch in batches
    }) != len(batches):
        raise IncrementalError(
            "Historical batch checksums are not unique."
        )

    return batches


def get_reference_partition(
    reference: CoreDatasets,
    label: str,
) -> CoreDatasets:
    """Select the expected core records for a historical period."""

    if label not in BATCH_LABELS:
        raise IncrementalError(
            "Unknown historical batch label."
        )

    periods = (
        reference.orders["order_datetime"]
        .dt.year
        .map(period_for_year)
    )

    orders = reference.orders.loc[
        periods.eq(label)
    ].reset_index(drop=True)

    items = reference.order_items.loc[
        reference.order_items["order_id"].isin(
            orders["order_id"]
        )
    ].reset_index(drop=True)

    return CoreDatasets(
        orders=orders,
        order_items=items,
        source_row_count=len(items),
    )


def verify_reference_partition(
    actual: CoreDatasets,
    expected: CoreDatasets,
) -> None:
    """Verify exact core values independently of source row order."""

    if actual.source_row_count != expected.source_row_count:
        raise IncrementalError(
            "Historical source row count mismatch."
        )

    try:

        for actual_frame, expected_frame, key in (
            (
                actual.orders,
                expected.orders,
                "order_id",
            ),
            (
                actual.order_items,
                expected.order_items,
                "order_item_id",
            ),
        ):

            pd.testing.assert_frame_equal(
                actual_frame.sort_values(key)
                .reset_index(drop=True),

                expected_frame.sort_values(key)
                .reset_index(drop=True),

                check_dtype=True,
                check_exact=True,
            )

    except AssertionError:

        raise IncrementalError(
            "Historical core values differ from Phase 2 references."
        ) from None


def run_historical_batch(
    connection: Connection,
    batch: HistoricalBatch,
    expected: CoreDatasets,
) -> IncrementalResult:
    """Commit one historical batch in an isolated test database.

    All batch changes, including its successful audit status,
    belong to one transaction.

    The caller must close the database connection.
    """

    if not connection.info.dbname.startswith(
        TEST_DATABASE_PREFIX
    ):
        raise IncrementalError(
            "Historical simulation requires an isolated test database."
        )

    if connection.autocommit:
        raise IncrementalError(
            "Historical loading requires transaction control."
        )

    try:

        acquire_pipeline_lock(connection)

        ensure_no_unfinished_batches(connection)

        successful_batch = find_successful_batch(
            connection,
            batch.metadata.sha256,
        )

        if successful_batch is not None:

            connection.rollback()

            return IncrementalResult(
                label=batch.label,
                batch_id=successful_batch,
                status="SKIPPED",
            )

        batch_id = create_batch(
            connection,
            batch.metadata,
        )

        staging = load_staging(
            connection=connection,
            batch_id=batch_id,
            metadata=batch.metadata,
            expected_column_count=(
                EXPECTED_SOURCE_COLUMN_COUNT
            ),
            expected_row_count=batch.row_count,
        )

        verify_audit_metadata(
            connection,
            batch_id,
            batch.metadata,
        )

        verified_rows = verify_source_to_staging(
            connection,
            batch_id,
            batch.metadata,
            expected_rows=batch.row_count,
        )

        if verified_rows != staging.staged_row_count:
            raise IncrementalError(
                "Historical staging reconciliation failed."
            )

        core = transform_staged_batch(
            connection,
            batch_id,
        )

        validate_core(
            core,
            full_source=False,
        )

        verify_reference_partition(
            core,
            expected,
        )

        dimensions = load_dimensions(
            connection,
            core,
            full_source=False,
        )

        orders = load_order_fulfillment(
            connection,
            core,
            full_source=False,
        )

        items = load_order_items(
            connection,
            core,
            full_source=False,
        )

        if (
            orders.inserted_rows != len(core.orders)
            or orders.existing_rows != 0
            or items.inserted_rows != len(core.order_items)
            or items.existing_rows != 0
        ):
            raise IncrementalError(
                "Unexpected overlapping historical fact records."
            )

        mark_batch_succeeded(
            connection,
            batch_id,
            source_row_count=staging.source_row_count,
            staged_row_count=staging.staged_row_count,
        )

        result = IncrementalResult(
            label=batch.label,
            batch_id=batch_id,
            status="SUCCEEDED",
            source_rows=staging.source_row_count,
            inserted_orders=orders.inserted_rows,
            inserted_items=items.inserted_rows,
            cumulative_orders=orders.total_rows,
            cumulative_items=items.total_rows,
            dimension_rows=sum(dimensions.counts.values()),
        )

        connection.commit()

        return result

    except BaseException:

        connection.rollback()

        raise