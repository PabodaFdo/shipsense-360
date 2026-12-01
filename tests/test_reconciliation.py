"""Tests for independent ShipSense 360 reconciliation."""

import csv
import os

from dataclasses import replace

import pytest

from psycopg.errors import RaiseException
from psycopg.types.json import Jsonb

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    EXPECTED_SOURCE_COLUMN_COUNT,
    SOURCE_ENCODING,
)

from src.etl.batch_manager import create_batch

from src.ingestion.extract import inspect_source
from src.ingestion.staging_loader import load_staging

from src.validation.reconciliation import (
    SQL_ACCEPTANCE_FILE,
    ReconciliationError,
    extract_acceptance_block,
    run_sql_acceptance,
    verify_audit_metadata,
    verify_source_to_staging,
    verify_dimension_source_values,
    verify_order_source_values,
)

from src.warehouse.connection import get_connection
from src.warehouse.dimension_loader import load_dimensions
from src.warehouse.fact_loader import load_order_fulfillment

from test_fact_loader import valid_core
from test_transformation import make_payload


requires_database = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def db_connection():
    """Provide a rollback-protected database connection."""

    connection = get_connection()

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def synthetic_source(tmp_path):
    """Create a synthetic CSV with the expected source column count."""

    file_path = tmp_path / "synthetic_source.csv"

    payload = make_payload(
        order_id="1001",
        item_id="5001",
    )

    extra_count = (
        EXPECTED_SOURCE_COLUMN_COUNT
        - len(APPROVED_SOURCE_COLUMNS)
    )

    extra_columns = [
        f"Excluded Test Field {index}"
        for index in range(extra_count)
    ]

    headers = [
        *APPROVED_SOURCE_COLUMNS,
        *extra_columns,
    ]

    with file_path.open(
        "w",
        encoding=SOURCE_ENCODING,
        newline="",
    ) as source:

        writer = csv.DictWriter(
            source,
            fieldnames=headers,
        )

        writer.writeheader()

        record = {
            column: payload[column]
            for column in APPROVED_SOURCE_COLUMNS
        }

        record.update({
            column: "Excluded synthetic value"
            for column in extra_columns
        })

        writer.writerow(record)

    return inspect_source(file_path)


def stage_test_source(
    connection,
    metadata,
):
    """Create a temporary audit batch and stage its source record."""

    batch_id = create_batch(
        connection,
        metadata,
    )

    load_staging(
        connection=connection,
        batch_id=batch_id,
        metadata=metadata,
        expected_column_count=EXPECTED_SOURCE_COLUMN_COUNT,
        expected_row_count=1,
    )

    return batch_id


def test_extract_existing_acceptance_block():

    script = SQL_ACCEPTANCE_FILE.read_text(
        encoding="utf-8-sig"
    )

    block = extract_acceptance_block(script)

    assert block.startswith("DO $test$")

    assert block.endswith("$test$;")

    assert "COMMIT;" not in block

    assert (
        "BEGIN TRANSACTION ISOLATION LEVEL"
        not in block
    )


@pytest.mark.parametrize(
    "problem",
    ["invalid_wrapper", "extra_statement"],
)
def test_invalid_sql_structure_rejected(problem):

    script = SQL_ACCEPTANCE_FILE.read_text(
        encoding="utf-8-sig"
    )

    if problem == "invalid_wrapper":

        script = script.replace(
            "BEGIN TRANSACTION ISOLATION LEVEL "
            "REPEATABLE READ READ ONLY;",
            "BEGIN;",
            1,
        )

    else:

        script += "\nSELECT 1;"

    with pytest.raises(
        ReconciliationError,
        match="Unexpected SQL acceptance script structure",
    ):

        extract_acceptance_block(script)


@requires_database
def test_exact_source_to_staging_reconciliation(
    db_connection,
    synthetic_source,
):

    batch_id = stage_test_source(
        db_connection,
        synthetic_source,
    )

    verify_audit_metadata(
        db_connection,
        batch_id,
        synthetic_source,
    )

    checked = verify_source_to_staging(
        db_connection,
        batch_id,
        synthetic_source,
        expected_rows=1,
    )

    assert checked == 1


@requires_database
def test_staging_value_mismatch_detected(
    db_connection,
    synthetic_source,
):

    batch_id = stage_test_source(
        db_connection,
        synthetic_source,
    )

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE staging.dataco_raw
            SET source_payload =
                source_payload || %s
            WHERE batch_id = %s
              AND source_row_number = 1;
            """,
            (
                Jsonb({"Order Id": "999999"}),
                batch_id,
            ),
        )

    with pytest.raises(
        ReconciliationError,
        match="Source-to-staging value mismatch",
    ):

        verify_source_to_staging(
            db_connection,
            batch_id,
            synthetic_source,
            expected_rows=1,
        )


@requires_database
def test_audit_checksum_mismatch_detected(
    db_connection,
    synthetic_source,
):

    batch_id = stage_test_source(
        db_connection,
        synthetic_source,
    )

    changed_metadata = replace(
        synthetic_source,
        sha256="0" * 64,
    )

    with pytest.raises(
        ReconciliationError,
        match="Audit batch metadata",
    ):

        verify_audit_metadata(
            db_connection,
            batch_id,
            changed_metadata,
        )


@requires_database
def test_dimension_attribute_mismatch_detected(
    db_connection,
    valid_core,
):

    load_dimensions(
        db_connection,
        valid_core,
    )

    counts = verify_dimension_source_values(
        db_connection,
        valid_core,
    )

    assert len(counts) == 7

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE warehouse.dim_product
            SET product_name = 'Incorrect Test Product'
            WHERE product_id = %s;
            """,
            (10,),
        )

    with pytest.raises(
        ReconciliationError,
        match="Dimension attribute mismatch",
    ):

        verify_dimension_source_values(
            db_connection,
            valid_core,
        )


@requires_database
def test_order_value_mismatch_detected(
    db_connection,
    valid_core,
):

    load_dimensions(
        db_connection,
        valid_core,
    )

    load_order_fulfillment(
        db_connection,
        valid_core,
    )

    checked = verify_order_source_values(
        db_connection,
        valid_core.orders,
    )

    assert checked == 2

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE warehouse.fact_order_fulfillment
            SET customer_id = %s
            WHERE order_id = %s;
            """,
            (999999, 1001),
        )

    with pytest.raises(
        ReconciliationError,
        match="Exact core-to-order fact value mismatch",
    ):

        verify_order_source_values(
            db_connection,
            valid_core.orders,
        )


@requires_database
def test_sql_acceptance_rejects_empty_warehouse(
    db_connection,
):

    # The initial full-load acceptance script must reject
    # the current unknown-only, empty-fact warehouse.

    with pytest.raises(
        RaiseException,
        match="expected",
    ):

        run_sql_acceptance(
            db_connection
        )