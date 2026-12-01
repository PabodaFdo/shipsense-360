"""ETL batch lifecycle management for ShipSense 360."""

from psycopg import Connection

from src.ingestion.extract import SourceMetadata


class BatchStateError(RuntimeError):
    """Raised when an ETL batch state transition is invalid."""


def create_batch(
    connection: Connection,
    metadata: SourceMetadata,
) -> int:
    """Create a new ingestion attempt and return its batch ID."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            INSERT INTO audit.etl_batch (
                source_filename,
                source_sha256,
                status
            )
            VALUES (%s, %s, 'STARTED')
            RETURNING batch_id;
            """,
            (
                metadata.filename,
                metadata.sha256,
            ),
        )

        result = cursor.fetchone()

    if result is None:
        raise RuntimeError(
            "Batch creation did not return a batch ID."
        )

    return int(result[0])


def find_successful_batch(
    connection: Connection,
    source_sha256: str,
) -> int | None:
    """Find the latest successful batch for the source checksum."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT batch_id
            FROM audit.etl_batch
            WHERE source_sha256 = %s
              AND status = 'SUCCEEDED'
            ORDER BY batch_id DESC
            LIMIT 1;
            """,
            (source_sha256,),
        )

        result = cursor.fetchone()

    if result is None:
        return None

    return int(result[0])


def mark_batch_succeeded(
    connection: Connection,
    batch_id: int,
    source_row_count: int,
    staged_row_count: int,
) -> None:
    """Mark a started batch as successfully completed."""

    if source_row_count < 0 or staged_row_count < 0:
        raise ValueError(
            "Record counts cannot be negative."
        )

    if source_row_count != staged_row_count:
        raise ValueError(
            "Source and staged record counts must match."
        )

    with connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE audit.etl_batch
            SET
                status = 'SUCCEEDED',
                finished_at = clock_timestamp(),
                source_row_count = %s,
                staged_row_count = %s,
                error_message = NULL
            WHERE batch_id = %s
              AND status = 'STARTED';
            """,
            (
                source_row_count,
                staged_row_count,
                batch_id,
            ),
        )

        if cursor.rowcount != 1:
            raise BatchStateError(
                f"Batch {batch_id} is missing "
                "or is not in STARTED status."
            )


def mark_batch_failed(
    connection: Connection,
    batch_id: int,
    error_message: str,
) -> None:
    """Mark a started batch as failed using a safe error summary."""

    error_message = error_message.strip()

    if not error_message:
        raise ValueError(
            "A failure message is required."
        )

    with connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE audit.etl_batch
            SET
                status = 'FAILED',
                finished_at = clock_timestamp(),
                error_message = %s
            WHERE batch_id = %s
              AND status = 'STARTED';
            """,
            (
                error_message,
                batch_id,
            ),
        )

        if cursor.rowcount != 1:
            raise BatchStateError(
                f"Batch {batch_id} is missing "
                "or is not in STARTED status."
            )