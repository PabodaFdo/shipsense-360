"""Centralized configuration for the ShipSense 360 ETL pipeline."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parents[1]

ENV_FILE = PROJECT_ROOT / ".env"

EXPECTED_DATABASE = "shipsense360"

SOURCE_FILE = (
    PROJECT_ROOT / "data" / "raw" / "DataCoSupplyChainDataset.csv"
)

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


class ConfigurationError(ValueError):
    """Raised when required ETL configuration is invalid."""


@dataclass(frozen=True)
class DatabaseSettings:
    """Validated PostgreSQL connection settings."""

    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)


def load_database_settings(
    env_file: Path = ENV_FILE,
    environ: Mapping[str, str] | None = None,
) -> DatabaseSettings:
    """Load database settings from a .env file and environment variables.

    Existing environment variables take precedence over .env values.
    """

    file_values = dotenv_values(
        env_file,
        interpolate=False,
    )

    environment = os.environ if environ is None else environ

    required_keys = (
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    )

    values = {
        key: environment.get(key, file_values.get(key))
        for key in required_keys
    }

    missing_keys = [
        key
        for key, value in values.items()
        if value is None or not value.strip()
    ]

    if missing_keys:
        raise ConfigurationError(
            "Missing database configuration: "
            + ", ".join(missing_keys)
        )

    try:
        port = int(values["DB_PORT"])

    except ValueError:
        raise ConfigurationError(
            "DB_PORT must be an integer."
        ) from None

    if not 1 <= port <= 65535:
        raise ConfigurationError(
            "DB_PORT must be between 1 and 65535."
        )

    database = values["DB_NAME"].strip()

    if database != EXPECTED_DATABASE:
        raise ConfigurationError(
            f"DB_NAME must be {EXPECTED_DATABASE}."
        )

    return DatabaseSettings(
        host=values["DB_HOST"].strip(),
        port=port,
        database=database,
        user=values["DB_USER"].strip(),
        password=values["DB_PASSWORD"],
    )