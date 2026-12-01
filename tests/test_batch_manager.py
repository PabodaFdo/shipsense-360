"""PostgreSQL integration tests for ETL batch management."""

import os
from uuid import uuid4

import pytest

from src.etl.batch_manager import (
    BatchStateError,
    create_batch,
    find_successful_batch,
    mark_batch_failed,
    mark_batch_succeeded,
)

from src.ingestion.extract import inspect_source
from src.warehouse.connection import get_connection


pytestmark = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def db_connection():
    """Open a database connection and roll back test changes."""

    connection = get_connection()

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def source_metadata(tmp_path):
    """Create a unique synthetic source file for testing."""

    source_file = tmp_path / "test_source.csv"

    source_file.write_text(
        f"test_id\n{uuid4()}\n",
        encoding="utf-8",
    )

    return inspect_source(source_file)


def test_create_batch(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                source_filename,
                source_sha256,
                status,
                finished_at
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        result = cursor.fetchone()

    assert batch_id > 0

    assert result == (
        source_metadata.filename,
        source_metadata.sha256,
        "STARTED",
        None,
    )


def test_successful_batch_lifecycle(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    assert find_successful_batch(
        db_connection,
        source_metadata.sha256,
    ) is None

    mark_batch_succeeded(
        db_connection,
        batch_id,
        source_row_count=1,
        staged_row_count=1,
    )

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                status,
                source_row_count,
                staged_row_count,
                finished_at,
                error_message
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        result = cursor.fetchone()

    assert result[0] == "SUCCEEDED"
    assert result[1] == 1
    assert result[2] == 1
    assert result[3] is not None
    assert result[4] is None

    assert find_successful_batch(
        db_connection,
        source_metadata.sha256,
    ) == batch_id


def test_failed_batch_lifecycle(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    mark_batch_failed(
        db_connection,
        batch_id,
        "Synthetic test failure.",
    )

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                status,
                finished_at,
                error_message
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        result = cursor.fetchone()

    assert result[0] == "FAILED"
    assert result[1] is not None
    assert result[2] == "Synthetic test failure."

    assert find_successful_batch(
        db_connection,
        source_metadata.sha256,
    ) is None


def test_invalid_successful_batch_counts(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    with pytest.raises(
        ValueError,
        match="must match",
    ):

        mark_batch_succeeded(
            db_connection,
            batch_id,
            source_row_count=10,
            staged_row_count=9,
        )


def test_negative_record_counts(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    with pytest.raises(
        ValueError,
        match="negative",
    ):

        mark_batch_succeeded(
            db_connection,
            batch_id,
            source_row_count=-1,
            staged_row_count=-1,
        )


def test_invalid_batch_state_transition(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    mark_batch_succeeded(
        db_connection,
        batch_id,
        source_row_count=1,
        staged_row_count=1,
    )

    with pytest.raises(BatchStateError):

        mark_batch_failed(
            db_connection,
            batch_id,
            "Invalid state transition.",
        )


def test_failed_batch_cannot_be_marked_successful(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    mark_batch_failed(
        db_connection,
        batch_id,
        "Synthetic test failure.",
    )

    with pytest.raises(BatchStateError):

        mark_batch_succeeded(
            db_connection,
            batch_id,
            source_row_count=1,
            staged_row_count=1,
        )


def test_blank_failure_message(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    with pytest.raises(
        ValueError,
        match="failure message",
    ):

        mark_batch_failed(
            db_connection,
            batch_id,
            "   ",
        )


def test_batch_transaction_rollback(
    db_connection,
    source_metadata,
):

    batch_id = create_batch(
        db_connection,
        source_metadata,
    )

    db_connection.rollback()

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        result = cursor.fetchone()

    assert result[0] == 0