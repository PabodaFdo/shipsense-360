"""Safe recovery of interrupted initial-load ETL batches."""

import argparse
import logging

from contextlib import closing

from psycopg import Connection

from src.etl.batch_manager import mark_batch_failed

from src.etl.pipeline import (
    PipelineError,
    acquire_pipeline_lock,
    ensure_initial_warehouse_state,
)

from src.warehouse.connection import get_connection


LOGGER = logging.getLogger("shipsense360.recovery")


class RecoveryError(RuntimeError):
    """Raised when interrupted batch recovery is unsafe."""


def recover_initial_batch(
    connection: Connection,
    batch_id: int,
) -> None:
    """Mark an interrupted initial-load batch as FAILED.

    Recovery is allowed only when no successful load exists
    and the warehouse remains in its initial state.

    The caller must commit or roll back and close the connection.
    """

    if connection.autocommit:
        raise RecoveryError(
            "Recovery requires transaction control."
        )

    if batch_id <= 0:
        raise RecoveryError(
            "Invalid batch identifier."
        )

    # Recovery and normal ETL execution use the same lock.

    acquire_pipeline_lock(connection)

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                status,
                source_row_count,
                staged_row_count,
                finished_at,
                error_message
            FROM audit.etl_batch
            WHERE batch_id = %s
            FOR UPDATE;
            """,
            (batch_id,),
        )

        batch = cursor.fetchone()

        if batch is None:
            raise RecoveryError(
                "Requested audit batch does not exist."
            )

        expected_state = (
            "STARTED",
            None,
            None,
            None,
            None,
        )

        if batch != expected_state:
            raise RecoveryError(
                "Recovery requires an unfinished STARTED batch."
            )

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM audit.etl_batch
            WHERE status = 'SUCCEEDED';
            """
        )

        if cursor.fetchone()[0] != 0:
            raise RecoveryError(
                "Initial-load recovery is not allowed "
                "after a successful committed load."
            )

    # Do not delete or truncate data during recovery.

    ensure_initial_warehouse_state(connection)

    mark_batch_failed(
        connection,
        batch_id,
        error_message=(
            "Interrupted initial load recovered after "
            "verification of empty staging and fact tables "
            "and unknown-only dimensions."
        ),
    )


def main() -> int:
    """Command-line interface for explicit batch recovery."""

    parser = argparse.ArgumentParser(
        description=(
            "Recover an interrupted ShipSense 360 initial load."
        )
    )

    parser.add_argument(
        "--batch-id",
        type=int,
        required=True,
        help="Exact identifier of the interrupted audit batch.",
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Explicitly authorize the audit status change.",
    )

    args = parser.parse_args()

    if not args.apply:
        parser.error(
            "Recovery requires the explicit --apply option."
        )

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:

        with closing(get_connection()) as connection:

            try:

                recover_initial_batch(
                    connection,
                    args.batch_id,
                )

                connection.commit()

            except BaseException:

                connection.rollback()

                raise

    except (RecoveryError, PipelineError) as exc:

        LOGGER.error(
            "Recovery rejected: %s",
            exc,
        )

        return 1

    except Exception as exc:

        LOGGER.error(
            "Recovery unsuccessful: %s. "
            "Inspect audit state before retrying.",
            type(exc).__name__,
        )

        return 1

    LOGGER.info(
        "Batch %d recovered and marked FAILED.",
        args.batch_id,
    )

    return 0


if __name__ == "__main__":

    raise SystemExit(main())