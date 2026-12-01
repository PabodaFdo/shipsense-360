"""Tests for ShipSense 360 ETL database configuration."""

from unittest.mock import patch

import pytest

from config.etl_config import (
    ConfigurationError,
    load_database_settings,
)
from src.warehouse.connection import get_connection


@pytest.fixture
def valid_env_file(tmp_path):
    """Create a temporary configuration with dummy credentials."""

    env_file = tmp_path / ".env"

    env_file.write_text(
        "DB_HOST=localhost\n"
        "DB_PORT=5432\n"
        "DB_NAME=shipsense360\n"
        "DB_USER=test_user\n"
        "DB_PASSWORD=test-only-password\n",
        encoding="utf-8",
    )

    return env_file


def test_load_valid_configuration(valid_env_file):

    settings = load_database_settings(
        env_file=valid_env_file,
        environ={},
    )

    assert settings.host == "localhost"
    assert settings.port == 5432
    assert settings.database == "shipsense360"
    assert settings.user == "test_user"
    assert settings.password == "test-only-password"


def test_missing_configuration(tmp_path):

    env_file = tmp_path / ".env"

    env_file.write_text(
        "DB_HOST=localhost\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ConfigurationError,
        match="Missing database configuration",
    ):
        load_database_settings(
            env_file=env_file,
            environ={},
        )


@pytest.mark.parametrize(
    "invalid_port",
    ["abc", "0", "-1", "65536"],
)
def test_invalid_port(valid_env_file, invalid_port):

    with pytest.raises(
        ConfigurationError,
        match="DB_PORT",
    ):
        load_database_settings(
            env_file=valid_env_file,
            environ={"DB_PORT": invalid_port},
        )


def test_incorrect_database(valid_env_file):

    with pytest.raises(
        ConfigurationError,
        match="DB_NAME",
    ):
        load_database_settings(
            env_file=valid_env_file,
            environ={"DB_NAME": "shipsense_360"},
        )


def test_environment_variable_precedence(valid_env_file):

    settings = load_database_settings(
        env_file=valid_env_file,
        environ={"DB_HOST": "127.0.0.1"},
    )

    assert settings.host == "127.0.0.1"


def test_password_not_exposed_in_representation(
    valid_env_file,
):

    settings = load_database_settings(
        env_file=valid_env_file,
        environ={},
    )

    assert "test-only-password" not in repr(settings)


def test_connection_configuration(valid_env_file):

    settings = load_database_settings(
        env_file=valid_env_file,
        environ={},
    )

    with patch(
        "src.warehouse.connection.psycopg.connect"
    ) as mock_connect:

        get_connection(settings)

        mock_connect.assert_called_once_with(
            host="localhost",
            port=5432,
            dbname="shipsense360",
            user="test_user",
            password="test-only-password",
            connect_timeout=10,
            application_name="shipsense360_etl",
            autocommit=False,
        )