"""Tests for approved-column extraction and staging ingestion."""

import csv
import os

import pytest

from config.etl_config import PROJECT_ROOT

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    SOURCE_ENCODING,
)

from src.etl.batch_manager import create_batch

from src.ingestion.csv_reader import (
    SourceValidationError,
    iter_source_chunks,
)

from src.ingestion.extract import inspect_source

from src.ingestion.staging_loader import (
    StagingValidationError,
    load_staging,
)

from src.warehouse.connection import get_connection


requires_database = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


def write_source(file_path, header, records):
    """Write a synthetic source CSV."""

    with file_path.open(
        "w",
        encoding=SOURCE_ENCODING,
        newline="",
    ) as source_file:

        writer = csv.writer(source_file)

        writer.writerow(header)
        writer.writerows(records)


@pytest.fixture
def synthetic_source(tmp_path):
    """Create a source with approved and unapproved fields."""

    source_file = tmp_path / "synthetic_source.csv"

    header = list(APPROVED_SOURCE_COLUMNS) + [
        "Customer Email",
        "Customer Password",
    ]

    expected_payloads = []

    records = []

    for index in range(1, 4):

        payload = {
            column: f"value-{index}"
            for column in APPROVED_SOURCE_COLUMNS
        }

        payload["Order Id"] = "001001"

        payload["Order Item Id"] = str(5000 + index)

        payload["Order Item Quantity"] = "2"

        payload["Sales"] = "149.9900"

        payload["Shipping Mode"] = " Standard Class "

        payload["Product Name"] = (
            'Café, "Special"\nEdition'
        )

        expected_payloads.append(payload)

        records.append(
            [payload[column] for column in APPROVED_SOURCE_COLUMNS]
            + [
                "test@example.invalid",
                "dummy-password",
            ]
        )

    write_source(
        source_file,
        header,
        records,
    )

    return source_file, expected_payloads


@pytest.fixture
def db_connection():
    """Roll back all PostgreSQL integration test changes."""

    connection = get_connection()

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


def test_allowlist_matches_phase2_mapping():

    mapping_path = (
        PROJECT_ROOT
        / "docs"
        / "data_dictionary"
        / "source_to_target_mapping.csv"
    )

    with mapping_path.open(
        encoding="utf-8-sig",
        newline="",
    ) as mapping_file:

        reader = csv.DictReader(mapping_file)

        mapped_fields = {
            source_field.strip()
            for row in reader
            for source_field
            in row["source_fields"].split(" | ")
        }

    assert len(APPROVED_SOURCE_COLUMNS) == 31

    assert set(APPROVED_SOURCE_COLUMNS) == mapped_fields


def test_chunk_extraction_and_raw_value_preservation(
    synthetic_source,
):

    source_file, expected_payloads = synthetic_source

    chunks = list(
        iter_source_chunks(
            source_file,
            chunk_size=2,
        )
    )

    assert len(chunks) == 2

    assert len(chunks[0]) == 2
    assert len(chunks[1]) == 1

    records = [
        record
        for chunk in chunks
        for record in chunk
    ]

    assert [number for number, _ in records] == [
        1, 2, 3
    ]

    assert [
        payload
        for _, payload in records
    ] == expected_payloads

    for _, payload in records:

        assert set(payload) == set(
            APPROVED_SOURCE_COLUMNS
        )

        assert "Customer Email" not in payload
        assert "Customer Password" not in payload


@pytest.mark.parametrize(
    "problem",
    ["missing", "duplicate", "unexpected_count"],
)
def test_invalid_source_header(
    tmp_path,
    problem,
):

    source_file = tmp_path / "invalid_header.csv"

    header = list(APPROVED_SOURCE_COLUMNS)

    expected_column_count = None

    if problem == "missing":

        header.remove("Order Id")

    elif problem == "duplicate":

        header.append("Order Id")

    else:

        expected_column_count = 53

    write_source(
        source_file,
        header,
        [["1"] * len(header)],
    )

    with pytest.raises(SourceValidationError):

        list(
            iter_source_chunks(
                source_file,
                expected_column_count=expected_column_count,
            )
        )


@pytest.mark.parametrize(
    "field_difference",
    [-1, 1],
)
def test_invalid_source_record_width(
    tmp_path,
    field_difference,
):

    source_file = tmp_path / "invalid_record.csv"

    header = list(APPROVED_SOURCE_COLUMNS)

    record = ["1"] * (
        len(header) + field_difference
    )

    write_source(
        source_file,
        header,
        [record],
    )

    with pytest.raises(
        SourceValidationError,
        match="Invalid field count",
    ):

        list(iter_source_chunks(source_file))


def test_header_only_source(tmp_path):

    source_file = tmp_path / "header_only.csv"

    write_source(
        source_file,
        list(APPROVED_SOURCE_COLUMNS),
        [],
    )

    with pytest.raises(
        SourceValidationError,
        match="no data records",
    ):

        list(iter_source_chunks(source_file))


def test_invalid_csv_chunk_size(synthetic_source):

    source_file, _ = synthetic_source

    with pytest.raises(
        ValueError,
        match="Chunk size",
    ):

        list(
            iter_source_chunks(
                source_file,
                chunk_size=0,
            )
        )


@requires_database
def test_postgresql_staging_load(
    db_connection,
    synthetic_source,
):

    source_file, expected_payloads = synthetic_source

    metadata = inspect_source(source_file)

    batch_id = create_batch(
        db_connection,
        metadata,
    )

    result = load_staging(
        connection=db_connection,
        batch_id=batch_id,
        metadata=metadata,
        chunk_size=2,
        expected_row_count=3,
    )

    assert result.source_row_count == 3
    assert result.staged_row_count == 3
    assert result.chunk_count == 2

    with db_connection.cursor() as cursor:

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

        staged_records = cursor.fetchall()

    assert staged_records == [
        (index, payload)
        for index, payload
        in enumerate(expected_payloads, start=1)
    ]


@requires_database
def test_duplicate_staging_load_rejected(
    db_connection,
    synthetic_source,
):

    source_file, _ = synthetic_source

    metadata = inspect_source(source_file)

    batch_id = create_batch(
        db_connection,
        metadata,
    )

    load_staging(
        db_connection,
        batch_id,
        metadata,
    )

    with pytest.raises(
        StagingValidationError,
        match="already contains",
    ):

        load_staging(
            db_connection,
            batch_id,
            metadata,
        )


@requires_database
def test_staging_batch_metadata_mismatch(
    db_connection,
    synthetic_source,
    tmp_path,
):

    source_file, _ = synthetic_source

    metadata = inspect_source(source_file)

    batch_id = create_batch(
        db_connection,
        metadata,
    )

    other_source = tmp_path / "different.csv"

    other_source.write_text(
        "different content",
        encoding=SOURCE_ENCODING,
    )

    other_metadata = inspect_source(other_source)

    with pytest.raises(
        StagingValidationError,
        match="metadata does not match",
    ):

        load_staging(
            db_connection,
            batch_id,
            other_metadata,
        )


@requires_database
def test_staging_transaction_rollback(
    db_connection,
    synthetic_source,
):

    source_file, _ = synthetic_source

    metadata = inspect_source(source_file)

    batch_id = create_batch(
        db_connection,
        metadata,
    )

    load_staging(
        db_connection,
        batch_id,
        metadata,
        expected_row_count=3,
    )

    db_connection.rollback()

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.dataco_raw
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        assert cursor.fetchone()[0] == 0

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM audit.etl_batch
            WHERE batch_id = %s;
            """,
            (batch_id,),
        )

        assert cursor.fetchone()[0] == 0