"""Bulk loading and validation of approved DataCo staging records."""

from dataclasses import dataclass

import psycopg

from psycopg import Connection
from psycopg.types.json import Jsonb

from config.etl_config import ConfigurationError

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    DEFAULT_CSV_CHUNK_SIZE,
    EXPECTED_SOURCE_COLUMN_COUNT,
    EXPECTED_SOURCE_ROW_COUNT,
)

from src.etl.batch_manager import create_batch

from src.ingestion.csv_reader import (
    SourceValidationError,
    iter_source_chunks,
)

from src.ingestion.extract import (
    SourceMetadata,
    inspect_source,
)

from src.warehouse.connection import get_connection


class StagingValidationError(RuntimeError):
    """Raised when staging validation fails."""


@dataclass(frozen=True)
class StagingLoadResult:
    """Verified results of a staging load operation."""

    batch_id: int
    source_row_count: int
    staged_row_count: int
    chunk_count: int


def validate_batch(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
) -> None:
    """Verify that the batch is valid for source staging."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                source_filename,
                source_sha256,
                status
            FROM audit.etl_batch
            WHERE batch_id = %s
            FOR UPDATE;
            """,
            (batch_id,),
        )

        result = cursor.fetchone()

        if result is None:
            raise StagingValidationError(
                f"Batch {batch_id} does not exist."
            )

        filename, checksum, status = result

        if status != "STARTED":
            raise StagingValidationError(
                "Only STARTED batches can receive staging records."
            )

        if (
            filename != metadata.filename
            or checksum != metadata.sha256
        ):
            raise StagingValidationError(
                "Batch metadata does not match the source file."
            )

        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM staging.dataco_raw
                WHERE batch_id = %s
            );
            """,
            (batch_id,),
        )

        if cursor.fetchone()[0]:
            raise StagingValidationError(
                "The batch already contains staging records."
            )


def validate_staging(
    connection: Connection,
    batch_id: int,
    expected_rows: int,
) -> int:
    """Validate staged counts, row numbers and JSONB payload keys."""

    approved_columns = list(APPROVED_SOURCE_COLUMNS)

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                COUNT(*),
                MIN(source_row_number),
                MAX(source_row_number),
                COUNT(*) FILTER (
                    WHERE NOT (
                        source_payload ?& %s::text[]
                    )
                    OR (
                        source_payload - %s::text[]
                    ) <> '{}'::jsonb
                )
            FROM staging.dataco_raw
            WHERE batch_id = %s;
            """,
            (
                approved_columns,
                approved_columns,
                batch_id,
            ),
        )

        (
            row_count,
            minimum_row,
            maximum_row,
            invalid_payload_count,
        ) = cursor.fetchone()

    if row_count != expected_rows:
        raise StagingValidationError(
            "Extracted and staged row counts do not match."
        )

    if (
        minimum_row != 1
        or maximum_row != expected_rows
    ):
        raise StagingValidationError(
            "Staging source row numbering is invalid."
        )

    if invalid_payload_count != 0:
        raise StagingValidationError(
            f"{invalid_payload_count} staging payloads contain "
            "missing or unapproved fields."
        )

    return int(row_count)


def load_staging(
    connection: Connection,
    batch_id: int,
    metadata: SourceMetadata,
    chunk_size: int = DEFAULT_CSV_CHUNK_SIZE,
    expected_column_count: int | None = None,
    expected_row_count: int | None = None,
) -> StagingLoadResult:
    """Extract approved records and load them using PostgreSQL COPY.

    Transaction control remains the caller's responsibility.
    """

    validate_batch(
        connection,
        batch_id,
        metadata,
    )

    source_row_count = 0
    chunk_count = 0

    with connection.cursor() as cursor:

        with cursor.copy(
            """
            COPY staging.dataco_raw (
                batch_id,
                source_row_number,
                source_payload
            )
            FROM STDIN
            """
        ) as copy:

            for chunk in iter_source_chunks(
                file_path=metadata.file_path,
                chunk_size=chunk_size,
                expected_column_count=expected_column_count,
            ):

                chunk_count += 1

                for source_row_number, payload in chunk:

                    copy.write_row(
                        (
                            batch_id,
                            source_row_number,
                            Jsonb(payload),
                        )
                    )

                    source_row_count += 1

    if (
        expected_row_count is not None
        and source_row_count != expected_row_count
    ):
        raise StagingValidationError(
            f"Expected {expected_row_count} source records, "
            f"found {source_row_count}."
        )

    # Verify that source content has not changed since inspection.

    current_metadata = inspect_source(
        metadata.file_path
    )

    if current_metadata != metadata:
        raise StagingValidationError(
            "Source file changed during staging ingestion."
        )

    staged_row_count = validate_staging(
        connection,
        batch_id,
        expected_rows=source_row_count,
    )

    return StagingLoadResult(
        batch_id=batch_id,
        source_row_count=source_row_count,
        staged_row_count=staged_row_count,
        chunk_count=chunk_count,
    )


def verify_actual_staging_load() -> None:
    """Test the full source load and roll back all test records."""

    metadata = inspect_source()

    with get_connection() as connection:

        try:

            batch_id = create_batch(
                connection,
                metadata,
            )

            result = load_staging(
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

            print("Staging verification successful.")
            print(f"Batch ID: {result.batch_id}")

            print(
                "Source rows: "
                f"{result.source_row_count:,}"
            )

            print(
                "Staged rows: "
                f"{result.staged_row_count:,}"
            )

            print(
                "Chunks processed: "
                f"{result.chunk_count}"
            )

            print(
                "Approved columns: "
                f"{len(APPROVED_SOURCE_COLUMNS)}"
            )

            print("Source checksum verification: PASS")
            print("Staging row numbering: PASS")
            print("Payload allowlist validation: PASS")
            print("Source-to-staging row count: PASS")

        finally:

            connection.rollback()

    print("Verification transaction rolled back.")


if __name__ == "__main__":

    try:
        verify_actual_staging_load()

    except (
        ConfigurationError,
        SourceValidationError,
        StagingValidationError,
    ) as exc:

        print(f"Staging verification failed: {exc}")

        raise SystemExit(1) from None

    except (psycopg.Error, OSError, RuntimeError) as exc:

        print(
            "Staging verification failed: "
            f"{type(exc).__name__}"
        )

        raise SystemExit(1) from None