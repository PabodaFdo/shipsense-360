"""Verify committed warehouse data and checksum replay behaviour."""

import argparse

from contextlib import closing

import pandas as pd

from config.etl_config import PROCESSED_DIR

from config.source_columns import EXPECTED_SOURCE_ROW_COUNT

from src.etl.pipeline import run_pipeline
from src.etl.transform import CoreDatasets

from src.ingestion.extract import inspect_source

from src.validation.core_validation import validate_core

from src.validation.reconciliation import (
    REPORT_PATH,
    run_sql_acceptance,
    verify_dimension_source_values,
    verify_order_source_values,
    verify_source_to_staging,
)

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import read_dimension_state

from src.warehouse.fact_loader import (
    read_order_fact_keys,
    verify_initial_order_fact,
)

from src.warehouse.item_fact_loader import (
    read_item_fact_keys,
    verify_initial_item_fact,
)


class CommittedLoadError(RuntimeError):
    """Raised when committed warehouse verification fails."""


def require(condition, message):
    """Reject an unsuccessful verification."""

    if not condition:
        raise CommittedLoadError(message)


def load_reference():
    """Read the previously verified Phase 2 core datasets."""

    reference = CoreDatasets(
        orders=pd.read_parquet(
            PROCESSED_DIR / "orders_core.parquet"
        ),
        order_items=pd.read_parquet(
            PROCESSED_DIR / "order_items_core.parquet"
        ),
        source_row_count=EXPECTED_SOURCE_ROW_COUNT,
    )

    validate_core(
        reference,
        full_source=True,
    )

    return reference


def verify_report(batch_id):
    """Verify that the report belongs to the committed batch."""

    report = pd.read_csv(REPORT_PATH)

    require(
        len(report) == 27,
        "Unexpected reconciliation report count.",
    )

    require(
        report["status"].eq("PASS").all(),
        "Reconciliation report contains failed checks.",
    )

    require(
        report["batch_id"].eq(batch_id).all(),
        "Report batch identifier mismatch.",
    )

    require(
        report["execution_status"].eq("SUCCEEDED").all(),
        "Report does not represent a committed load.",
    )


def verify_committed_state(metadata, reference):
    """Independently verify committed data in a new read-only session."""

    with closing(get_connection()) as connection:

        try:

            connection.execute(
                """
                SET TRANSACTION ISOLATION LEVEL
                REPEATABLE READ READ ONLY;
                """
            )

            require(
                connection.info.dbname == "shipsense360",
                "Unexpected database.",
            )

            audits = connection.execute(
                """
                SELECT
                    batch_id,
                    source_filename,
                    source_sha256,
                    status,
                    source_row_count,
                    staged_row_count,
                    started_at,
                    finished_at,
                    error_message
                FROM audit.etl_batch
                ORDER BY batch_id;
                """
            ).fetchall()

            require(
                len(audits) == 1,
                "Expected exactly one committed initial batch.",
            )

            audit = audits[0]

            batch_id = audit[0]

            require(
                audit[1:6] == (
                    metadata.filename,
                    metadata.sha256,
                    "SUCCEEDED",
                    EXPECTED_SOURCE_ROW_COUNT,
                    EXPECTED_SOURCE_ROW_COUNT,
                ),
                "Committed audit metadata mismatch.",
            )

            require(
                audit[6] is not None
                and audit[7] is not None
                and audit[7] >= audit[6]
                and audit[8] is None,
                "Invalid committed audit lifecycle.",
            )

            total_staged = connection.execute(
                """
                SELECT COUNT(*)
                FROM staging.dataco_raw;
                """
            ).fetchone()[0]

            require(
                total_staged == EXPECTED_SOURCE_ROW_COUNT,
                "Unexpected committed staging count.",
            )

            verified_rows = verify_source_to_staging(
                connection,
                batch_id,
                metadata,
                expected_rows=EXPECTED_SOURCE_ROW_COUNT,
            )

            require(
                verified_rows == EXPECTED_SOURCE_ROW_COUNT,
                "Committed staging values do not reconcile.",
            )

            dimensions = verify_dimension_source_values(
                connection,
                reference,
                full_source=True,
            )

            require(
                sum(dimensions.values()) == 5_050,
                "Committed dimension count mismatch.",
            )

            require(
                verify_order_source_values(
                    connection,
                    reference.orders,
                ) == 65_752,
                "Committed order values do not reconcile.",
            )

            verify_initial_order_fact(connection)

            totals = verify_initial_item_fact(
                connection,
                reference,
            )

            run_sql_acceptance(connection)

            order_keys = read_order_fact_keys(
                connection
            )

            item_keys = read_item_fact_keys(
                connection
            )

            require(
                set(order_keys)
                == set(reference.orders["order_id"]),
                "Committed order identifiers mismatch.",
            )

            require(
                set(item_keys)
                == set(reference.order_items["order_item_id"]),
                "Committed item identifiers mismatch.",
            )

            snapshot = (
                audits,
                read_dimension_state(connection),
                order_keys,
                item_keys,
                total_staged,
            )

            print(f"\nCommitted batch ID: {batch_id}")
            print("Audit lifecycle: PASS")
            print("Source checksum: PASS")
            print("Exact source-to-staging values: PASS")
            print("Dimension members: 5,050")
            print("Order facts: 65,752")
            print("Item facts: 180,519")
            print("Total quantity: 384,079")
            print("Exact fact values: PASS")
            print("SQL acceptance tests: PASS")

            for column, total in totals.items():

                print(
                    f"{column}: PASS | "
                    f"Actual={total:.12f}"
                )

            return batch_id, snapshot

        finally:

            connection.rollback()


def main():
    """Verify the permanent initial load and optionally replay it."""

    parser = argparse.ArgumentParser(
        description="Verify the committed ShipSense 360 warehouse."
    )

    parser.add_argument(
        "--verify-replay",
        action="store_true",
        help="Replay the existing successful source checksum.",
    )

    args = parser.parse_args()

    try:

        metadata = inspect_source()

        reference = load_reference()

        batch_id, before = verify_committed_state(
            metadata,
            reference,
        )

        verify_report(batch_id)

        print("Committed reconciliation report: PASS")

        if args.verify_replay:

            require(
                inspect_source() == metadata,
                "Source changed before replay.",
            )

            replay = run_pipeline(commit=True)

            require(
                replay.status == "SKIPPED",
                "Committed checksum replay was not skipped.",
            )

            require(
                replay.batch_id == batch_id,
                "Replay returned a different batch identifier.",
            )

            after_batch, after = verify_committed_state(
                metadata,
                reference,
            )

            require(
                after_batch == batch_id and before == after,
                "Committed warehouse changed during replay.",
            )

            verify_report(batch_id)

            print("\nCHECKSUM REPLAY VERIFICATION")
            print("Replay status: SKIPPED")
            print("New audit batches: 0")
            print("New order facts: 0")
            print("New item facts: 0")
            print("Stable dimension keys: PASS")
            print("Stable order and item keys: PASS")
            print("Unchanged committed warehouse: PASS")

        print("\nCOMMITTED WAREHOUSE VERIFICATION: PASS")

        return 0

    except CommittedLoadError as exc:

        print(f"Verification failed: {exc}")

        return 1

    except Exception as exc:

        print(
            "Verification failed: "
            f"{type(exc).__name__}"
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())