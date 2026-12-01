"""Central ETL orchestration for ShipSense 360."""

import argparse
import logging

from contextlib import closing
from dataclasses import dataclass
from time import perf_counter

from psycopg import Connection

from config.source_columns import (
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
)

from src.etl.batch_manager import (
    create_batch,
    find_successful_batch,
    mark_batch_failed,
    mark_batch_succeeded,
)

from src.etl.transform import (
    reconcile_core_references,
    transform_staged_batch,
)

from src.ingestion.extract import (
    SourceMetadata,
    inspect_source,
)

from src.ingestion.staging_loader import load_staging

from src.validation.core_validation import validate_core

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    load_dimensions,
    read_dimension_state,
)

from src.warehouse.fact_loader import load_order_fulfillment

from src.warehouse.item_fact_loader import load_order_items

from src.validation.reconciliation import (
    ReconciliationReport,
    reconcile_initial_load,
    save_reconciliation_report,
)


LOGGER = logging.getLogger("shipsense360.etl")

PIPELINE_LOCK_ID = 360004011


class PipelineError(RuntimeError):
    """Raised when pipeline execution cannot safely continue."""


@dataclass(frozen=True)
class LoadSummary:
    """Verified counts and reconciliation evidence."""

    source_rows: int
    staged_rows: int
    dimension_rows: int
    order_rows: int
    item_rows: int

    reconciliation: ReconciliationReport | None = None


@dataclass(frozen=True)
class PipelineResult:
    """Final outcome of a pipeline execution."""

    status: str
    batch_id: int
    summary: LoadSummary | None = None


def acquire_pipeline_lock(
    connection: Connection,
) -> None:
    """Prevent overlapping executions of this ETL pipeline."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT pg_try_advisory_lock(%s::bigint);
            """,
            (PIPELINE_LOCK_ID,),
        )

        acquired = cursor.fetchone()[0]

    if not acquired:
        raise PipelineError(
            "Another ETL pipeline execution holds the lock."
        )


def ensure_no_unfinished_batches(
    connection: Connection,
) -> None:
    """Reject unresolved STARTED batches pending investigation."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM audit.etl_batch
            WHERE status = 'STARTED';
            """
        )

        unfinished = cursor.fetchone()[0]

    if unfinished != 0:
        raise PipelineError(
            "Unfinished audit batches require recovery review."
        )


def ensure_initial_warehouse_state(
    connection: Connection,
) -> None:
    """Protect the initial-load pipeline from unexpected target data."""

    state = read_dimension_state(connection)

    if any(state.values()):
        raise PipelineError(
            "Initial load requires unknown-only dimensions."
        )

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                (
                    SELECT COUNT(*)
                    FROM staging.dataco_raw
                ),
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

        counts = cursor.fetchone()

    if counts != (0, 0, 0):
        raise PipelineError(
            "Initial load requires empty staging and fact tables."
        )


def execute_etl(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
) -> LoadSummary:
    """Execute the complete initial-load ETL transaction."""

    LOGGER.info(
        "Stage 1: Source staging started."
    )

    staging = load_staging(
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

    LOGGER.info(
        "Source staging completed: %s records.",
        f"{staging.staged_row_count:,}",
    )

    LOGGER.info(
        "Stage 2: Core transformation started."
    )

    core = transform_staged_batch(
        connection,
        batch_id,
    )

    if (
        core.source_row_count
        != staging.staged_row_count
    ):
        raise PipelineError(
            "Staging-to-core record count mismatch."
        )

    LOGGER.info(
        "Core transformation completed: "
        "%s orders and %s items.",
        f"{len(core.orders):,}",
        f"{len(core.order_items):,}",
    )

    LOGGER.info(
        "Stage 3: Data quality validation started."
    )

    quality = validate_core(
        core,
        full_source=True,
    )

    reconcile_core_references(core)

    for status in ("PASS", "WARN", "INFO", "FAIL"):

        count = int(
            quality["status"].eq(status).sum()
        )

        LOGGER.info(
            "Core quality %s: %d",
            status,
            count,
        )

    LOGGER.info(
        "Exact Phase 2 reference reconciliation: PASS."
    )

    LOGGER.info(
        "Stage 4: Dimension loading started."
    )

    dimensions = load_dimensions(
        connection,
        core,
        full_source=True,
    )

    LOGGER.info(
        "Dimension loading completed: %s members.",
        f"{sum(dimensions.counts.values()):,}",
    )

    LOGGER.info(
        "Stage 5: Order fulfillment loading started."
    )

    orders = load_order_fulfillment(
        connection,
        core,
        full_source=True,
    )

    if (
        orders.inserted_rows != len(core.orders)
        or orders.existing_rows != 0
    ):
        raise PipelineError(
            "Unexpected initial order fact insert counts."
        )

    LOGGER.info(
        "Order fulfillment loading completed: %s records.",
        f"{orders.total_rows:,}",
    )

    LOGGER.info(
        "Stage 6: Order item loading started."
    )

    items = load_order_items(
        connection,
        core,
        full_source=True,
    )

    if (
        items.inserted_rows != len(core.order_items)
        or items.existing_rows != 0
    ):
        raise PipelineError(
            "Unexpected initial item fact insert counts."
        )

    LOGGER.info(
        "Order item loading completed: %s records.",
        f"{items.total_rows:,}",
    )

    LOGGER.info(
        "Stage 7: Independent source-to-target "
        "reconciliation started."
    )

    reconciliation = reconcile_initial_load(
        connection=connection,
        batch_id=batch_id,
        metadata=metadata,
        core=core,
    )

    report_frame = reconciliation.to_frame()

    for record in reconciliation.rows:

        LOGGER.info(
            "Reconciliation %s: %s",
            record["status"],
            record["check"],
        )

    LOGGER.info(
        "Reconciliation checks passed: %d",
        len(report_frame),
    )

    LOGGER.info(
        "Warehouse reconciliation completed."
    )

    return LoadSummary(
        source_rows=staging.source_row_count,
        staged_rows=staging.staged_row_count,
        dimension_rows=sum(dimensions.counts.values()),
        order_rows=orders.total_rows,
        item_rows=items.total_rows,
        reconciliation=reconciliation,
    )

def run_pipeline(
    commit: bool = False,
) -> PipelineResult:
    """Run the initial-load pipeline with explicit transaction control."""

    started_at = perf_counter()

    mode = (
        "PERMANENT"
        if commit
        else "DRY_RUN"
    )

    LOGGER.info(
        "ShipSense 360 ETL started. Mode: %s",
        mode,
    )

    metadata = inspect_source()

    LOGGER.info(
        "Source filename: %s",
        metadata.filename,
    )

    LOGGER.info(
        "Source SHA-256: %s",
        metadata.sha256,
    )

    batch_id = None

    audit_persisted = False

    data_commit_attempted = False

    # Closing the connection also releases the session advisory lock.

    with closing(get_connection()) as connection:

        try:

            if connection.autocommit:
                raise PipelineError(
                    "Pipeline requires transaction control."
                )

            acquire_pipeline_lock(connection)

            LOGGER.info(
                "Pipeline advisory lock acquired."
            )

            ensure_no_unfinished_batches(connection)

            # Check for a previously successful permanent load.

            if commit:

                successful_batch = find_successful_batch(
                    connection,
                    metadata.sha256,
                )

                if successful_batch is not None:

                    connection.rollback()

                    LOGGER.info(
                        "Source already processed successfully. "
                        "Skipping batch %d.",
                        successful_batch,
                    )

                    return PipelineResult(
                        status="SKIPPED",
                        batch_id=successful_batch,
                    )

            ensure_initial_warehouse_state(
                connection
            )

            batch_id = create_batch(
                connection,
                metadata,
            )

            LOGGER.info(
                "Audit batch created: %d",
                batch_id,
            )

            if commit:

                # Persist STARTED independently of warehouse data.

                connection.commit()

                audit_persisted = True

                LOGGER.info(
                    "STARTED audit status committed."
                )

            summary = execute_etl(
                connection,
                batch_id,
                metadata,
            )

            # Success status and data belong to the same transaction.

            mark_batch_succeeded(
                connection,
                batch_id,
                source_row_count=summary.source_rows,
                staged_row_count=summary.staged_rows,
            )

            if commit:

                data_commit_attempted = True

                connection.commit()

                status = "SUCCEEDED"

                LOGGER.info(
                    "Warehouse data and audit success committed."
                )

            else:

                connection.rollback()

                status = "DRY_RUN_SUCCEEDED"

                LOGGER.info(
                    "Dry-run transaction rolled back."
                )

            LOGGER.info(
                "Pipeline status: %s",
                status,
            )

            LOGGER.info(
                "Execution duration: %.2f seconds",
                perf_counter() - started_at,
            )

            return PipelineResult(
                status=status,
                batch_id=batch_id,
                summary=summary,
            )

        except BaseException as exc:

            # Roll back database changes before recording failure.

            rollback_succeeded = False

            try:

                connection.rollback()

                rollback_succeeded = True

            except Exception:

                LOGGER.error(
                    "Rollback could not be confirmed. "
                    "Database recovery review required."
                )

            if (
                commit
                and audit_persisted
                and batch_id is not None
                and rollback_succeeded
                and not data_commit_attempted
            ):

                try:

                    # Use a safe summary rather than raw exception data.

                    mark_batch_failed(
                        connection,
                        batch_id,
                        error_message=(
                            "ETL execution failed: "
                            f"{type(exc).__name__}"
                        ),
                    )

                    connection.commit()

                    LOGGER.error(
                        "FAILED audit status committed."
                    )

                except Exception:

                    LOGGER.error(
                        "Failure audit could not be confirmed. "
                        "Recovery review required."
                    )

                    try:

                        connection.rollback()

                    except Exception:

                        pass

            elif data_commit_attempted:

                LOGGER.error(
                    "Final commit outcome may be uncertain. "
                    "Inspect database and audit state before retrying."
                )

            elif commit and batch_id is not None:

                LOGGER.error(
                    "Check audit state before retrying the batch."
                )

            LOGGER.error(
                "Pipeline failed: %s",
                type(exc).__name__,
            )

            raise


def main() -> int:
    """Command-line entry point."""

    parser = argparse.ArgumentParser(
        description=(
            "Run the ShipSense 360 initial-load ETL pipeline."
        )
    )

    parser.add_argument(
        "--commit",
        action="store_true",
        help=(
            "Permanently commit warehouse data. "
            "Without this option, all changes are rolled back."
        ),
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:

        result = run_pipeline(
            commit=args.commit,
        )

    except KeyboardInterrupt:

        LOGGER.error(
            "Pipeline interrupted."
        )

        return 130

    except Exception as exc:

        if isinstance(exc, PipelineError):

            LOGGER.error("%s", exc)

        else:

            LOGGER.error(
                "Execution unsuccessful: %s",
                type(exc).__name__,
            )

        return 1

    print("\nPIPELINE EXECUTION SUMMARY\n")

    print(f"Status: {result.status}")

    print(f"Batch ID: {result.batch_id}")

    if result.summary is not None:

        summary = result.summary

        print(
            f"Source records: {summary.source_rows:,}"
        )

        print(
            f"Staged records: {summary.staged_rows:,}"
        )

        print(
            f"Dimension rows: {summary.dimension_rows:,}"
        )

        print(
            f"Order facts: {summary.order_rows:,}"
        )

        print(
            f"Item facts: {summary.item_rows:,}"
        )

        if summary.reconciliation is not None:

            try:

                report_path = save_reconciliation_report(
                    report=summary.reconciliation,
                    batch_id=result.batch_id,
                    execution_status=result.status,
                )

            except OSError:

                LOGGER.error(
                    "Pipeline finished, but the reconciliation "
                    "report could not be saved."
                )

                return 2

            print(
                "Reconciliation checks: "
                f"{len(summary.reconciliation.rows)}"
            )

            print(
                f"Reconciliation report: {report_path}"
            )

    return 0


if __name__ == "__main__":

    raise SystemExit(main())