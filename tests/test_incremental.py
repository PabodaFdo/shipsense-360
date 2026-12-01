"""Tests for historical incremental loading."""

import csv
import os

from contextlib import closing
from dataclasses import asdict, replace
from time import perf_counter

import pandas as pd
import pytest

from config.etl_config import (
    PROJECT_ROOT,
    PROCESSED_DIR,
)

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
    SOURCE_ENCODING,
)

from src.etl.incremental import (
    BATCH_LABELS,
    IncrementalError,
    create_historical_batches,
    get_reference_partition,
    period_for_year,
    run_historical_batch,
    verify_reference_partition,
)

from src.etl.transform import CoreDatasets

from src.ingestion.extract import inspect_source

from src.validation.core_validation import validate_core

from src.validation.reconciliation import (
    verify_dimension_source_values,
    verify_order_source_values,
)

from src.warehouse.fact_loader import (
    verify_initial_order_fact,
)

from src.warehouse.item_fact_loader import (
    verify_initial_item_fact,
    verify_item_relationships,
)

from test_fact_loader import valid_core

from test_pipeline_recovery import (
    isolated_database,
    read_audit_records,
    read_warehouse_snapshot,
)

from test_transformation import make_payload


requires_incremental = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_INCREMENTAL_TESTS") != "1",
    reason="Full-source incremental simulation is opt-in.",
)


REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "etl"
    / "incremental_load_simulation.csv"
)


def write_test_source(path, specifications):
    """Create a synthetic 53-column source file."""

    excluded = [
        f"Excluded Test Field {index}"
        for index in range(
            EXPECTED_SOURCE_COLUMN_COUNT
            - len(APPROVED_SOURCE_COLUMNS)
        )
    ]

    headers = [
        *APPROVED_SOURCE_COLUMNS,
        *excluded,
    ]

    with path.open(
        "w",
        encoding=SOURCE_ENCODING,
        newline="",
    ) as source:

        writer = csv.DictWriter(
            source,
            fieldnames=headers,
        )

        writer.writeheader()

        for order_id, item_id, timestamp in specifications:

            payload = make_payload(
                order_id=order_id,
                item_id=item_id,
            )

            payload[
                "order date (DateOrders)"
            ] = timestamp

            record = {
                column: payload[column]
                for column in APPROVED_SOURCE_COLUMNS
            }

            record.update({
                column: "Excluded synthetic value"
                for column in excluded
            })

            writer.writerow(record)

    return inspect_source(path)


def test_period_boundaries():

    assert period_for_year(2015) == "2015"

    assert period_for_year(2016) == "2016"

    assert period_for_year(2017) == "2017_2018"

    assert period_for_year(2018) == "2017_2018"

    with pytest.raises(
        IncrementalError,
        match="outside the simulation period",
    ):

        period_for_year(2019)


def test_partition_preserves_orders_and_redacts_fields(
    tmp_path,
):

    metadata = write_test_source(
        tmp_path / "synthetic.csv",
        [
            ("1001", "5001", "12/31/2015 23:59"),
            ("1002", "5002", "1/1/2016 00:00"),
            ("1003", "5003", "1/1/2017 00:00"),
            ("1003", "5004", "1/1/2017 00:00"),
            ("1004", "5005", "1/1/2018 00:00"),
        ],
    )

    batches = create_historical_batches(
        metadata,
        tmp_path / "batches",
        expected_rows=5,
    )

    assert [
        batch.label
        for batch in batches
    ] == list(BATCH_LABELS)

    assert [
        batch.row_count
        for batch in batches
    ] == [1, 1, 3]

    approved = set(APPROVED_SOURCE_COLUMNS)

    def read_records(path):

        with path.open(
            "r",
            encoding=SOURCE_ENCODING,
            newline="",
        ) as source:

            return list(
                csv.DictReader(source)
            )

    original = {
        row["Order Item Id"]: row
        for row in read_records(metadata.file_path)
    }

    actual_ids = set()

    order_batches = {}

    for batch in batches:

        records = read_records(
            batch.metadata.file_path
        )

        for record in records:

            item_id = record["Order Item Id"]

            assert item_id not in actual_ids

            actual_ids.add(item_id)

            for column, value in record.items():

                if column in approved:

                    assert value == original[item_id][column]

                else:

                    assert value == ""

            order_batches.setdefault(
                record["Order Id"],
                set(),
            ).add(batch.label)

    assert actual_ids == set(original)

    assert order_batches["1003"] == {
        "2017_2018"
    }

    assert all(
        len(labels) == 1
        for labels in order_batches.values()
    )


def test_split_order_rejected(tmp_path):

    metadata = write_test_source(
        tmp_path / "conflicting.csv",
        [
            ("1001", "5001", "12/31/2015 23:59"),
            ("1001", "5002", "1/1/2016 00:00"),
        ],
    )

    with pytest.raises(
        IncrementalError,
        match="order spans multiple historical batches",
    ):

        create_historical_batches(
            metadata,
            tmp_path / "batches",
            expected_rows=2,
        )


def test_reference_partition_value_mismatch(valid_core):

    expected = get_reference_partition(
        valid_core,
        "2017_2018",
    )

    verify_reference_partition(
        valid_core,
        expected,
    )

    changed_items = expected.order_items.copy()

    changed_items.loc[
        0,
        "recorded_item_profit",
    ] = -99.50

    changed = replace(
        expected,
        order_items=changed_items,
    )

    with pytest.raises(
        IncrementalError,
        match="differ from Phase 2 references",
    ):

        verify_reference_partition(
            changed,
            expected,
        )


def assert_existing_keys_preserved(before, after):
    """Verify existing surrogate keys survive incremental loads."""

    before_dimensions, before_orders, before_items = before

    after_dimensions, after_orders, after_items = after

    for table, members in before_dimensions.items():

        for business_key, record in members.items():

            assert business_key in after_dimensions[table]

            assert (
                after_dimensions[table][business_key][0]
                == record[0]
            )

    for order_id, key in before_orders.items():

        assert after_orders[order_id] == key

    for item_id, key in before_items.items():

        assert after_items[item_id] == key


@requires_incremental
def test_full_historical_incremental_load(
    isolated_database,
    tmp_path,
):
    """Load all historical records across three committed batches."""

    started_at = perf_counter()

    metadata = inspect_source()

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

    batches = create_historical_batches(
        metadata,
        tmp_path / "historical_batches",
        expected_rows=EXPECTED_SOURCE_ROW_COUNT,
    )

    assert len(batches) == 3

    report_rows = []

    results = []

    cumulative_orders = 0

    cumulative_items = 0

    with closing(isolated_database()) as connection:

        previous_snapshot = read_warehouse_snapshot(
            connection
        )

    print("\nHISTORICAL INCREMENTAL LOAD\n")

    for batch in batches:

        expected = get_reference_partition(
            reference,
            batch.label,
        )

        assert batch.row_count == len(
            expected.order_items
        )

        batch_started_at = perf_counter()

        with closing(isolated_database()) as connection:

            result = run_historical_batch(
                connection,
                batch,
                expected,
            )

        duration = perf_counter() - batch_started_at

        assert result.status == "SUCCEEDED"

        assert result.inserted_orders == len(
            expected.orders
        )

        assert result.inserted_items == len(
            expected.order_items
        )

        cumulative_orders += len(expected.orders)

        cumulative_items += len(expected.order_items)

        assert result.cumulative_orders == cumulative_orders

        assert result.cumulative_items == cumulative_items

        # Verify the committed result from a new connection.

        with closing(isolated_database()) as connection:

            current_snapshot = read_warehouse_snapshot(
                connection
            )

            assert_existing_keys_preserved(
                previous_snapshot,
                current_snapshot,
            )

            assert len(current_snapshot[1]) == (
                cumulative_orders
            )

            assert len(current_snapshot[2]) == (
                cumulative_items
            )

            actual_staged = connection.execute(
                """
                SELECT COUNT(*)
                FROM staging.dataco_raw
                WHERE batch_id = %s;
                """,
                (result.batch_id,),
            ).fetchone()[0]

            assert actual_staged == batch.row_count

            audit = connection.execute(
                """
                SELECT
                    source_sha256,
                    status,
                    source_row_count,
                    staged_row_count,
                    finished_at IS NOT NULL,
                    error_message
                FROM audit.etl_batch
                WHERE batch_id = %s;
                """,
                (result.batch_id,),
            ).fetchone()

            assert audit == (
                batch.metadata.sha256,
                "SUCCEEDED",
                batch.row_count,
                batch.row_count,
                True,
                None,
            )

        previous_snapshot = current_snapshot

        results.append(result)

        report_row = asdict(result)

        report_row["source_sha256"] = (
            batch.metadata.sha256
        )

        report_row["duration_seconds"] = round(
            duration,
            3,
        )

        report_rows.append(report_row)

        print(
            f"Batch {batch.label}: PASS | "
            f"Orders inserted={result.inserted_orders:,} | "
            f"Items inserted={result.inserted_items:,} | "
            f"Cumulative orders={cumulative_orders:,} | "
            f"Cumulative items={cumulative_items:,} | "
            f"Dimensions={result.dimension_rows:,} | "
            f"Duration={duration:.2f}s"
        )

    # Reconcile the complete warehouse after all committed batches.

    assert cumulative_orders == 65_752

    assert cumulative_items == 180_519

    assert results[-1].dimension_rows == 5_050

    with closing(isolated_database()) as connection:

        dimension_counts = verify_dimension_source_values(
            connection,
            reference,
            full_source=True,
        )

        assert sum(dimension_counts.values()) == 5_050

        assert verify_order_source_values(
            connection,
            reference.orders,
        ) == 65_752

        verify_initial_order_fact(connection)

        financial_totals = verify_initial_item_fact(
            connection,
            reference,
        )

        verify_item_relationships(connection)

        total_staged = connection.execute(
            """
            SELECT COUNT(*)
            FROM staging.dataco_raw;
            """
        ).fetchone()[0]

        assert total_staged == 180_519

        audits_before = read_audit_records(connection)

        assert len(audits_before) == 3

        assert all(
            row[1] == "SUCCEEDED"
            for row in audits_before
        )

        final_snapshot = read_warehouse_snapshot(
            connection
        )

    print("\nFINAL WAREHOUSE RECONCILIATION\n")

    print("Total source and staging records: 180,519")
    print("Total dimension rows: 5,050")
    print("Total order facts: 65,752")
    print("Total item facts: 180,519")
    print("Total quantity: 384,079")
    print("Exact order and item values: PASS")
    print("Dimension attributes and calendar: PASS")
    print("Parent and shared dimension relationships: PASS")
    print("Existing surrogate keys preserved: PASS")
    print("Committed audit batches: 3")

    for column, total in financial_totals.items():

        print(
            f"{column}: PASS | "
            f"Actual={total:.12f}"
        )

    # Replay all three historical batch checksums.

    print("\nHISTORICAL CHECKSUM REPLAY\n")

    for batch, original_result, report_row in zip(
        batches,
        results,
        report_rows,
    ):

        expected = get_reference_partition(
            reference,
            batch.label,
        )

        with closing(isolated_database()) as connection:

            replay = run_historical_batch(
                connection,
                batch,
                expected,
            )

        assert replay.status == "SKIPPED"

        assert replay.batch_id == original_result.batch_id

        assert replay.inserted_orders == 0

        assert replay.inserted_items == 0

        report_row["replay_status"] = replay.status

        print(
            f"Batch {batch.label}: SKIPPED | "
            "New order facts=0 | New item facts=0"
        )

    with closing(isolated_database()) as connection:

        assert read_audit_records(connection) == audits_before

        assert read_warehouse_snapshot(
            connection
        ) == final_snapshot

        assert connection.execute(
            "SELECT COUNT(*) FROM staging.dataco_raw;"
        ).fetchone()[0] == 180_519

        assert verify_order_source_values(
            connection,
            reference.orders,
        ) == 65_752

        verify_initial_item_fact(
            connection,
            reference,
        )

    assert inspect_source(metadata.file_path) == metadata

    # Persist summary evidence only after all checks succeed.

    for row in report_rows:

        row["final_reconciliation"] = "PASS"

    report = pd.DataFrame(report_rows)

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_report = REPORT_PATH.with_suffix(".tmp")

    report.to_csv(
        temporary_report,
        index=False,
        encoding="utf-8-sig",
    )

    temporary_report.replace(REPORT_PATH)

    print("\nIncremental simulation: PASS")

    print("Duplicate committed batches: 0")

    print("Duplicate order and item inserts on replay: 0")

    print("Final surrogate-key stability: PASS")

    print(f"Simulation report: {REPORT_PATH}")

    print(
        "Total simulation duration: "
        f"{perf_counter() - started_at:.2f} seconds"
    )