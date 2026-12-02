"""Unit tests for the read-only EDA extraction module."""

from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import pandas as pd
import pytest

from src.eda import extraction


@pytest.fixture(autouse=True)
def prevent_real_connections(monkeypatch):
    """Prevent accidental live database access during unit tests."""

    def unexpected_connection(*args, **kwargs):
        pytest.fail(
            "Unit tests must not open a real database connection."
        )

    monkeypatch.setattr(
        extraction,
        "get_connection",
        unexpected_connection,
    )


@pytest.fixture
def mock_database(monkeypatch):
    """Provide a simulated PostgreSQL connection and cursor."""

    connection = MagicMock()

    cursor = (
        connection.cursor.return_value
        .__enter__.return_value
    )

    cursor.fetchone.return_value = (
        "shipsense360",
        "on",
        "repeatable read",
    )

    monkeypatch.setattr(
        extraction,
        "get_connection",
        Mock(return_value=connection),
    )

    return connection, cursor


@pytest.mark.parametrize(
    "columns, query, view_name, expected_count",
    [
        (
            extraction.LOGISTICS_COLUMNS,
            extraction.LOGISTICS_QUERY,
            extraction.LOGISTICS_VIEW,
            38,
        ),
        (
            extraction.COMMERCIAL_COLUMNS,
            extraction.COMMERCIAL_QUERY,
            extraction.COMMERCIAL_VIEW,
            37,
        ),
    ],
)
def test_explicit_column_projection(
    columns,
    query,
    view_name,
    expected_count,
):
    """Require unique, explicit and privacy-aware projections."""

    assert len(columns) == expected_count
    assert len(columns) == len(set(columns))

    assert set(
        extraction.SHARED_COLUMNS
    ).issubset(columns)

    assert "SELECT *" not in query.upper()
    assert f"FROM {view_name}" in query

    forbidden_columns = {
        "customer_id",
        "customer_key",
        "customer_email",
        "customer_password",
        "customer_fname",
        "customer_lname",
        "customer_street",
        "customer_zipcode",
        "order_zipcode",
    }

    assert forbidden_columns.isdisjoint(columns)


def test_read_only_connection_configuration(
    mock_database,
):
    """Verify transaction safeguards and normal cleanup."""

    connection, cursor = mock_database

    with extraction.read_only_connection() as result:

        assert result is connection

    statements = [
        " ".join(command.args[0].split())
        for command in cursor.execute.call_args_list
    ]

    assert statements[0] == (
        "SET TRANSACTION "
        "ISOLATION LEVEL REPEATABLE READ, READ ONLY;"
    )

    assert statements[1] == (
        "SET LOCAL statement_timeout = '120s';"
    )

    assert statements[2] == (
        "SET LOCAL lock_timeout = '5s';"
    )

    assert statements[3] == (
        "SET LOCAL application_name = "
        "'shipsense360_eda';"
    )

    assert "current_database()" in statements[4]

    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


@pytest.mark.parametrize(
    "database, read_only, isolation",
    [
        ("unexpected_database", "on", "repeatable read"),
        ("shipsense360", "off", "repeatable read"),
        ("shipsense360", "on", "read committed"),
    ],
)
def test_rejects_unsafe_transaction(
    mock_database,
    database,
    read_only,
    isolation,
):
    """Reject unexpected database or transaction settings."""

    connection, cursor = mock_database

    cursor.fetchone.return_value = (
        database,
        read_only,
        isolation,
    )

    with pytest.raises(
        RuntimeError,
        match="EDA requires",
    ):

        with extraction.read_only_connection():

            pytest.fail(
                "An unsafe connection must not be yielded."
            )

    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


def test_connection_cleanup_after_exception(
    mock_database,
):
    """Require rollback and closure when analytical code fails."""

    connection, _ = mock_database

    with pytest.raises(
        ValueError,
        match="Simulated analytical failure",
    ):

        with extraction.read_only_connection():

            raise ValueError(
                "Simulated analytical failure"
            )

    connection.rollback.assert_called_once()
    connection.close.assert_called_once()
    connection.commit.assert_not_called()


def test_dataframe_batched_fetch(
    mock_database,
    monkeypatch,
):
    """Combine multiple fetch batches without dropping records."""

    connection, cursor = mock_database

    monkeypatch.setattr(
        extraction,
        "FETCH_BATCH_SIZE",
        2,
    )

    columns = ("order_id", "quantity")

    cursor.description = [
        SimpleNamespace(name=column)
        for column in columns
    ]

    cursor.fetchmany.side_effect = [
        [(1, 2), (2, 3)],
        [(3, 1)],
        [],
    ]

    query = "SELECT order_id, quantity FROM synthetic_data;"

    result = extraction._read_dataframe(
        connection,
        query,
        columns,
    )

    expected = pd.DataFrame({
        "order_id": [1, 2, 3],
        "quantity": [2, 3, 1],
    })

    pd.testing.assert_frame_equal(
        result,
        expected,
    )

    cursor.execute.assert_called_once_with(query)

    assert cursor.fetchmany.call_args_list == [
        call(2),
        call(2),
        call(2),
    ]


def test_empty_dataframe_preserves_columns(
    mock_database,
):
    """Preserve the expected schema when a query returns no rows."""

    connection, cursor = mock_database

    columns = ("order_id", "quantity")

    cursor.description = [
        SimpleNamespace(name=column)
        for column in columns
    ]

    cursor.fetchmany.return_value = []

    result = extraction._read_dataframe(
        connection,
        "SELECT order_id, quantity FROM synthetic_data;",
        columns,
    )

    assert result.empty
    assert result.shape == (0, 2)
    assert tuple(result.columns) == columns


@pytest.mark.parametrize(
    "description, message",
    [
        (
            None,
            "returned no column metadata",
        ),
        (
            [SimpleNamespace(name="unexpected_column")],
            "do not match the expected schema",
        ),
    ],
)
def test_rejects_unexpected_query_metadata(
    mock_database,
    description,
    message,
):
    """Stop extraction when result metadata is invalid."""

    connection, cursor = mock_database

    cursor.description = description

    with pytest.raises(
        RuntimeError,
        match=message,
    ):

        extraction._read_dataframe(
            connection,
            "SELECT order_id FROM synthetic_data;",
            ("order_id",),
        )

    cursor.fetchmany.assert_not_called()


def test_extract_marts_uses_same_connection(
    mock_database,
    monkeypatch,
):
    """Extract both analytical grains using one connection."""

    connection, _ = mock_database

    expected_logistics = pd.DataFrame({
        "order_id": [1, 2],
    })

    expected_commercial = pd.DataFrame({
        "order_item_id": [10, 11, 12],
        "order_id": [1, 1, 2],
    })

    read_dataframe = Mock(
        side_effect=[
            expected_logistics,
            expected_commercial,
        ],
    )

    monkeypatch.setattr(
        extraction,
        "_read_dataframe",
        read_dataframe,
    )

    logistics, commercial = extraction.extract_marts(
        connection
    )

    pd.testing.assert_frame_equal(
        logistics,
        expected_logistics,
    )

    pd.testing.assert_frame_equal(
        commercial,
        expected_commercial,
    )

    assert read_dataframe.call_args_list == [
        call(
            connection,
            extraction.LOGISTICS_QUERY,
            extraction.LOGISTICS_COLUMNS,
        ),
        call(
            connection,
            extraction.COMMERCIAL_QUERY,
            extraction.COMMERCIAL_COLUMNS,
        ),
    ]


def test_load_eda_data_uses_guarded_connection(
    monkeypatch,
):
    """Require the public loader to use the guarded context."""

    connection = MagicMock()

    context = MagicMock()
    context.__enter__.return_value = connection

    guarded_connection = Mock(
        return_value=context,
    )

    monkeypatch.setattr(
        extraction,
        "read_only_connection",
        guarded_connection,
    )

    expected_logistics = pd.DataFrame({
        "order_id": [1],
    })

    expected_commercial = pd.DataFrame({
        "order_item_id": [10],
        "order_id": [1],
    })

    extract_marts = Mock(
        return_value=(
            expected_logistics,
            expected_commercial,
        ),
    )

    monkeypatch.setattr(
        extraction,
        "extract_marts",
        extract_marts,
    )

    logistics, commercial = extraction.load_eda_data()

    guarded_connection.assert_called_once()
    context.__enter__.assert_called_once()
    context.__exit__.assert_called_once()

    extract_marts.assert_called_once_with(
        connection
    )

    pd.testing.assert_frame_equal(
        logistics,
        expected_logistics,
    )

    pd.testing.assert_frame_equal(
        commercial,
        expected_commercial,
    )