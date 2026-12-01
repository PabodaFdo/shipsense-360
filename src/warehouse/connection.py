"""Reusable PostgreSQL connectivity for ShipSense 360."""

import psycopg
from psycopg import Connection

from config.etl_config import (
    ConfigurationError,
    DatabaseSettings,
    load_database_settings,
)


def get_connection(
    settings: DatabaseSettings | None = None,
) -> Connection:
    """Create a PostgreSQL connection with transaction support."""

    if settings is None:
        settings = load_database_settings()

    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.database,
        user=settings.user,
        password=settings.password,
        connect_timeout=10,
        application_name="shipsense360_etl",
        autocommit=False,
    )


def verify_connection() -> None:
    """Verify database identity and required staging tables."""

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    current_database(),
                    current_user,
                    current_setting('server_version'),
                    current_setting('application_name'),
                    to_regclass('audit.etl_batch'),
                    to_regclass('staging.dataco_raw');
                """
            )

            result = cursor.fetchone()

    if result is None:
        raise RuntimeError(
            "Database verification returned no result."
        )

    (
        database,
        user,
        version,
        application_name,
        audit_table,
        staging_table,
    ) = result

    if audit_table is None or staging_table is None:
        raise RuntimeError(
            "Required audit or staging table is missing."
        )

    print("PostgreSQL connection successful.")
    print(f"Database: {database}")
    print(f"User: {user}")
    print(f"Server version: {version}")
    print(f"Application: {application_name}")
    print(f"Audit table: {audit_table}")
    print(f"Staging table: {staging_table}")


if __name__ == "__main__":

    try:
        verify_connection()

    except ConfigurationError as exc:
        print(f"Configuration error: {exc}")
        raise SystemExit(1) from None

    except psycopg.Error as exc:
        print(
            "PostgreSQL verification failed: "
            f"{type(exc).__name__}"
        )
        raise SystemExit(1) from None

    except RuntimeError as exc:
        print(f"Verification error: {exc}")
        raise SystemExit(1) from None