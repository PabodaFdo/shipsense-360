"""Isolated PostgreSQL tests for committed ETL transactions."""

import csv
import os

from contextlib import closing
from uuid import uuid4

import psycopg
import pytest

from psycopg import sql

from config.etl_config import load_database_settings

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    EXPECTED_SOURCE_COLUMN_COUNT,
    SOURCE_ENCODING,
)

from src.etl import pipeline

from src.etl.batch_manager import create_batch

from src.etl.pipeline import (
    LoadSummary,
    PipelineError,
    acquire_pipeline_lock,
    ensure_initial_warehouse_state,
    run_pipeline,
)

from src.etl.recovery import (
    RecoveryError,
    recover_initial_batch,
)

from src.etl.transform import transform_staged_batch

from src.ingestion.extract import inspect_source
from src.ingestion.staging_loader import load_staging

from src.validation.reconciliation import (
    verify_audit_metadata,
    verify_source_to_staging,
    verify_dimension_source_values,
    verify_order_source_values,
)

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    load_dimensions,
    read_dimension_state,
)

from src.warehouse.fact_loader import (
    load_order_fulfillment,
    read_order_fact_keys,
)

from src.warehouse.item_fact_loader import (
    load_order_items,
    read_item_fact_keys,
    verify_item_relationships,
    verify_item_source_values,
)

from test_transformation import make_payload


pytestmark = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_RECOVERY_TESTS") != "1",
    reason="Committed recovery tests are opt-in.",
)


@pytest.fixture(scope="module")
def isolated_database():
    """Create a disposable clone of the initial project database."""

    settings = load_database_settings()

    original_database = "shipsense360"

    test_database = (
        "shipsense360_etl_test_"
        + uuid4().hex[:12]
    )

    # Verify the main project database before cloning.

    with closing(get_connection()) as original:

        assert original.info.dbname == original_database

        ensure_initial_warehouse_state(original)

        audit_count = original.execute(
            "SELECT COUNT(*) FROM audit.etl_batch;"
        ).fetchone()[0]

        assert audit_count == 0

        original.rollback()

    # Use a maintenance connection to create the scratch database.
    # Credentials come from the existing secure configuration.

    with closing(
        psycopg.connect(
            host=settings.host,
            port=settings.port,
            dbname="postgres",
            user=settings.user,
            password=settings.password,
            autocommit=True,
            connect_timeout=10,
        )
    ) as admin:

        admin.execute(
            sql.SQL(
                "CREATE DATABASE {} TEMPLATE {}"
            ).format(
                sql.Identifier(test_database),
                sql.Identifier(original_database),
            )
        )

        print(
            f"\nIsolated database created: {test_database}"
        )

        def connect_test():
            """Connect exclusively to the disposable database."""

            connection = psycopg.connect(
                host=settings.host,
                port=settings.port,
                dbname=test_database,
                user=settings.user,
                password=settings.password,
                autocommit=False,
                connect_timeout=10,
                application_name=(
                    "shipsense360_recovery_test"
                ),
            )

            if connection.info.dbname != test_database:

                connection.close()

                raise RuntimeError(
                    "Unexpected test database connection."
                )

            return connection

        try:

            yield connect_test

        finally:

            # Never remove the original project database.

            if not test_database.startswith(
                "shipsense360_etl_test_"
            ):
                raise RuntimeError(
                    "Unsafe test database cleanup rejected."
                )

            admin.execute(
                sql.SQL(
                    "DROP DATABASE {}"
                ).format(
                    sql.Identifier(test_database)
                )
            )

            print(
                f"\nIsolated database removed: {test_database}"
            )


@pytest.fixture
def synthetic_source(tmp_path):
    """Create two synthetic orders containing three items."""

    path = tmp_path / "recovery_test_source.csv"

    first = make_payload(
        order_id="1001",
        item_id="5001",
    )

    second = make_payload(
        order_id="1001",
        item_id="5002",
    )

    third = make_payload(
        order_id="1002",
        item_id="5003",
    )

    for payload in (first, second, third):

        payload[
            "Days for shipment (scheduled)"
        ] = "4"

    third["Delivery Status"] = "Shipping canceled"

    third["Late_delivery_risk"] = "0"

    extra_columns = [
        f"Excluded Test Field {index}"
        for index in range(
            EXPECTED_SOURCE_COLUMN_COUNT
            - len(APPROVED_SOURCE_COLUMNS)
        )
    ]

    headers = [
        *APPROVED_SOURCE_COLUMNS,
        *extra_columns,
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

        for payload in (first, second, third):

            record = {
                column: payload[column]
                for column in APPROVED_SOURCE_COLUMNS
            }

            record.update({
                column: "Excluded synthetic value"
                for column in extra_columns
            })

            writer.writerow(record)

    return inspect_source(path)


def execute_synthetic_etl(
    connection,
    batch_id,
    metadata,
):
    """Execute real ETL operations using a small synthetic source."""

    staging = load_staging(
        connection=connection,
        batch_id=batch_id,
        metadata=metadata,
        expected_column_count=EXPECTED_SOURCE_COLUMN_COUNT,
        expected_row_count=3,
    )

    core = transform_staged_batch(
        connection,
        batch_id,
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

    verify_audit_metadata(
        connection,
        batch_id,
        metadata,
    )

    assert verify_source_to_staging(
        connection,
        batch_id,
        metadata,
        expected_rows=3,
    ) == 3

    verify_dimension_source_values(
        connection,
        core,
    )

    assert verify_order_source_values(
        connection,
        core.orders,
    ) == 2

    assert verify_item_source_values(
        connection,
        core.order_items,
    ) == 3

    verify_item_relationships(connection)

    return LoadSummary(
        source_rows=staging.source_row_count,
        staged_rows=staging.staged_row_count,
        dimension_rows=sum(dimensions.counts.values()),
        order_rows=orders.total_rows,
        item_rows=items.total_rows,
    )


def read_audit_records(connection):
    """Read committed audit records without exposing source values."""

    return connection.execute(
        """
        SELECT
            batch_id,
            status,
            source_row_count,
            staged_row_count,
            error_message,
            finished_at IS NOT NULL
        FROM audit.etl_batch
        ORDER BY batch_id;
        """
    ).fetchall()


def read_warehouse_snapshot(connection):
    """Read dimensions and fact surrogate-key mappings."""

    return (
        read_dimension_state(connection),
        read_order_fact_keys(connection),
        read_item_fact_keys(connection),
    )


def test_real_session_lock(isolated_database):
    """Verify advisory locks across independent PostgreSQL sessions."""

    with closing(isolated_database()) as first:

        with closing(isolated_database()) as second:

            acquire_pipeline_lock(first)

            # Session locks must survive a transaction commit.

            first.commit()

            with pytest.raises(
                PipelineError,
                match="Another ETL pipeline execution",
            ):

                acquire_pipeline_lock(second)

            second.rollback()

        # Closing the first connection releases its session lock.

    with closing(isolated_database()) as third:

        acquire_pipeline_lock(third)

        third.rollback()


def test_committed_failure_recovery_and_replay(
    isolated_database,
    synthetic_source,
    monkeypatch,
):
    """Verify real commits, rollback, recovery and replay."""

    # Redirect only the pipeline's connection and source entry points.
    # The transaction controller and database loaders remain real.

    monkeypatch.setattr(
        pipeline,
        "get_connection",
        isolated_database,
    )

    monkeypatch.setattr(
        pipeline,
        "inspect_source",
        lambda: synthetic_source,
    )

    # --------------------------------------------------------
    # Scenario 1: Fail after loading data, before final commit.
    # --------------------------------------------------------

    def injected_failure(
        connection,
        batch_id,
        metadata,
    ):

        execute_synthetic_etl(
            connection,
            batch_id,
            metadata,
        )

        raise RuntimeError(
            "Synthetic failure before final commit."
        )

    monkeypatch.setattr(
        pipeline,
        "execute_etl",
        injected_failure,
    )

    with pytest.raises(
        RuntimeError,
        match="Synthetic failure before final commit",
    ):

        run_pipeline(commit=True)

    # Verify rollback and persistent audit from a new session.

    with closing(isolated_database()) as connection:

        ensure_initial_warehouse_state(connection)

        audits = read_audit_records(connection)

        assert len(audits) == 1

        failed_batch = audits[0]

        assert failed_batch[1] == "FAILED"

        assert failed_batch[2] is None

        assert failed_batch[3] is None

        assert failed_batch[4] == (
            "ETL execution failed: RuntimeError"
        )

        assert failed_batch[5] is True

    print(
        "\nPASS: Failed batch retained; all data changes rolled back."
    )

    # --------------------------------------------------------
    # Scenario 2: Simulate interruption after STARTED commit.
    # --------------------------------------------------------

    with closing(isolated_database()) as connection:

        interrupted_batch = create_batch(
            connection,
            synthetic_source,
        )

        connection.commit()

        execute_synthetic_etl(
            connection,
            interrupted_batch,
            synthetic_source,
        )

        # Deliberately close without committing data.
        # PostgreSQL must roll back the unfinished transaction.

    with closing(isolated_database()) as connection:

        ensure_initial_warehouse_state(connection)

        audits = read_audit_records(connection)

        assert len(audits) == 2

        assert audits[-1][0] == interrupted_batch

        assert audits[-1][1] == "STARTED"

        assert audits[-1][5] is False

    monkeypatch.setattr(
        pipeline,
        "execute_etl",
        execute_synthetic_etl,
    )

    with pytest.raises(
        PipelineError,
        match="Unfinished audit batches",
    ):

        run_pipeline(commit=True)

    print(
        "PASS: Interrupted batch detected; unsafe retry rejected."
    )

    # --------------------------------------------------------
    # Scenario 3: Recover the interrupted batch explicitly.
    # --------------------------------------------------------

    with closing(isolated_database()) as connection:

        recover_initial_batch(
            connection,
            interrupted_batch,
        )

        connection.commit()

    with closing(isolated_database()) as connection:

        ensure_initial_warehouse_state(connection)

        audits = read_audit_records(connection)

        assert len(audits) == 2

        assert [
            record[1]
            for record in audits
        ] == [
            "FAILED",
            "FAILED",
        ]

        assert audits[-1][5] is True

        assert "Interrupted initial load recovered" in (
            audits[-1][4]
        )

    # An already recovered batch cannot be recovered twice.

    with closing(isolated_database()) as connection:

        with pytest.raises(
            RecoveryError,
            match="unfinished STARTED batch",
        ):

            recover_initial_batch(
                connection,
                interrupted_batch,
            )

        connection.rollback()

    print(
        "PASS: Explicit recovery completed; repeat recovery rejected."
    )

    # --------------------------------------------------------
    # Scenario 4: Retry and commit successfully.
    # --------------------------------------------------------

    first = run_pipeline(commit=True)

    assert first.status == "SUCCEEDED"

    assert first.summary.source_rows == 3

    assert first.summary.staged_rows == 3

    assert first.summary.order_rows == 2

    assert first.summary.item_rows == 3

    with closing(isolated_database()) as connection:

        audits_before = read_audit_records(connection)

        assert len(audits_before) == 3

        assert [
            record[1]
            for record in audits_before
        ] == [
            "FAILED",
            "FAILED",
            "SUCCEEDED",
        ]

        successful_batch = audits_before[-1]

        assert successful_batch == (
            first.batch_id,
            "SUCCEEDED",
            3,
            3,
            None,
            True,
        )

        assert connection.execute(
            "SELECT COUNT(*) FROM staging.dataco_raw;"
        ).fetchone()[0] == 3

        snapshot_before = read_warehouse_snapshot(
            connection
        )

        assert len(snapshot_before[1]) == 2

        assert len(snapshot_before[2]) == 3

        core = transform_staged_batch(
            connection,
            first.batch_id,
        )

        verify_item_relationships(connection)

        assert verify_item_source_values(
            connection,
            core.order_items,
        ) == 3

    print(
        "PASS: Data and SUCCEEDED status persisted across sessions."
    )

    # --------------------------------------------------------
    # Scenario 5: Replay the identical source checksum.
    # --------------------------------------------------------

    replay = run_pipeline(commit=True)

    assert replay.status == "SKIPPED"

    assert replay.batch_id == first.batch_id

    assert replay.summary is None

    with closing(isolated_database()) as connection:

        assert read_audit_records(
            connection
        ) == audits_before

        assert read_warehouse_snapshot(
            connection
        ) == snapshot_before

    print(
        "PASS: Checksum replay created no duplicate batch or facts."
    )

    # --------------------------------------------------------
    # Scenario 6: Repeat the committed dimension and fact loads.
    # --------------------------------------------------------

    with closing(isolated_database()) as connection:

        load_dimensions(
            connection,
            core,
            full_source=False,
        )

        order_replay = load_order_fulfillment(
            connection,
            core,
            full_source=False,
        )

        item_replay = load_order_items(
            connection,
            core,
            full_source=False,
        )

        assert order_replay.inserted_rows == 0

        assert order_replay.existing_rows == 2

        assert item_replay.inserted_rows == 0

        assert item_replay.existing_rows == 3

        connection.commit()

    with closing(isolated_database()) as connection:

        assert read_warehouse_snapshot(
            connection
        ) == snapshot_before

        assert read_audit_records(
            connection
        ) == audits_before

        assert verify_item_source_values(
            connection,
            core.order_items,
        ) == 3

        verify_item_relationships(connection)

    print(
        "PASS: Committed reload preserved fact and dimension keys."
    )

    # --------------------------------------------------------
    # Scenario 7: Recovery must not alter a successful batch.
    # --------------------------------------------------------

    with closing(isolated_database()) as connection:

        with pytest.raises(
            RecoveryError,
            match="unfinished STARTED batch",
        ):

            recover_initial_batch(
                connection,
                first.batch_id,
            )

        connection.rollback()

    with closing(isolated_database()) as connection:

        assert read_audit_records(
            connection
        ) == audits_before

        assert read_warehouse_snapshot(
            connection
        ) == snapshot_before

    print(
        "PASS: Successful committed batch protected from recovery."
    )