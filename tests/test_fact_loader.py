"""Tests for ShipSense 360 order fulfillment fact loading."""

import os

from datetime import date, datetime

import pytest

from psycopg import sql

from src.etl.transform import transform_core

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    DimensionLoadError,
    load_dimensions,
    get_dimension_lookups,
)

from src.warehouse.fact_loader import (
    FactLoadError,
    ORDER_FACT_COLUMNS,
    build_order_fact_rows,
    load_order_fulfillment,
    read_order_fact_keys,
)

from test_transformation import make_payload


requires_database = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def valid_core():
    """Generate two orders containing three order items."""

    first = make_payload(
        order_id="1001",
        item_id="5001",
    )

    second = make_payload(
        order_id="1001",
        item_id="5002",
    )

    third = make_payload(
        order_id="1002",
        item_id="5003",
    )

    for payload in (first, second, third):

        payload[
            "Days for shipment (scheduled)"
        ] = "4"

    third["Delivery Status"] = "Shipping canceled"

    third["Late_delivery_risk"] = "0"

    return transform_core([
        [first],
        [second, third],
    ])


@pytest.fixture
def synthetic_lookups():
    """Provide deterministic synthetic dimension mappings."""

    return {
        "dim_date": {
            (date(2017, 1, 10),): 11,
            (date(2017, 1, 15),): 12,
        },
        "dim_shipping_mode": {
            ("Standard Class",): 13,
        },
        "dim_destination": {
            (
                "LATAM",
                "South America",
                "Brazil",
                "Sao Paulo",
                "Sao Paulo",
            ): 14,
        },
        "dim_customer_segment": {
            ("Consumer",): 15,
        },
        "dim_fulfillment_outcome": {
            ("Late delivery",): 16,
            ("Shipping canceled",): 17,
        },
        "dim_order_status": {
            ("COMPLETE",): 18,
        },
    }


@pytest.fixture
def db_connection():
    """Use a rollback-protected PostgreSQL transaction."""

    connection = get_connection()

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


def test_order_fact_row_mapping(
    valid_core,
    synthetic_lookups,
):

    rows = list(
        build_order_fact_rows(
            valid_core.orders,
            synthetic_lookups,
        )
    )

    # Two order records, not three item records.

    assert len(rows) == 2

    assert len(rows[0]) == 17

    assert len(ORDER_FACT_COLUMNS) == 17

    assert rows[0] == (
        1001,
        101,
        11,
        12,
        13,
        14,
        15,
        16,
        18,
        datetime(2017, 1, 10, 10, 30),
        datetime(2017, 1, 15, 10, 30),
        1,
        5,
        4,
        1,
        1,
        False,
    )

    cancelled = dict(
        zip(
            ORDER_FACT_COLUMNS,
            rows[1],
        )
    )

    assert cancelled["order_id"] == 1002

    assert cancelled[
        "fulfillment_outcome_key"
    ] == 17

    assert cancelled[
        "late_delivery_risk_source"
    ] == 0

    assert cancelled[
        "is_shipping_cancelled"
    ] is True

    assert cancelled["order_count"] == 1


@pytest.mark.parametrize(
    "problem",
    ["missing", "unknown"],
)
def test_invalid_dimension_reference(
    valid_core,
    synthetic_lookups,
    problem,
):

    if problem == "missing":

        synthetic_lookups[
            "dim_shipping_mode"
        ].clear()

    else:

        synthetic_lookups[
            "dim_shipping_mode"
        ][("Standard Class",)] = 0

    with pytest.raises(
        DimensionLoadError,
        match="unresolved dimension business key",
    ):

        list(
            build_order_fact_rows(
                valid_core.orders,
                synthetic_lookups,
            )
        )


@requires_database
def test_order_fact_loading_and_repeatability(
    db_connection,
    valid_core,
):

    load_dimensions(
        db_connection,
        valid_core,
    )

    first = load_order_fulfillment(
        db_connection,
        valid_core,
    )

    assert first.source_rows == 2

    assert first.inserted_rows == 2

    assert first.existing_rows == 0

    first_keys = read_order_fact_keys(
        db_connection
    )

    lookups = get_dimension_lookups(
        db_connection
    )

    expected = sorted(
        build_order_fact_rows(
            valid_core.orders,
            lookups,
        )
    )

    with db_connection.cursor() as cursor:

        cursor.execute(
            sql.SQL(
                """
                SELECT {}
                FROM warehouse.fact_order_fulfillment
                WHERE order_id IN (%s, %s)
                ORDER BY order_id;
                """
            ).format(
                sql.SQL(", ").join(
                    sql.Identifier(column)
                    for column in ORDER_FACT_COLUMNS
                )
            ),
            (1001, 1002),
        )

        actual = cursor.fetchall()

    assert actual == expected

    second = load_order_fulfillment(
        db_connection,
        valid_core,
    )

    second_keys = read_order_fact_keys(
        db_connection
    )

    assert second.inserted_rows == 0

    assert second.existing_rows == 2

    assert second.total_rows == first.total_rows

    assert first_keys == second_keys

    assert first_keys[1001] > 0

    assert first_keys[1002] > 0

    assert first_keys[1001] != first_keys[1002]


@requires_database
def test_conflicting_existing_order_rejected(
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

    # Simulate a historical fact correction without an
    # explicitly approved correction policy.

    valid_core.orders.loc[
        0,
        "customer_id",
    ] = 999999

    with pytest.raises(
        FactLoadError,
        match="conflicting target records",
    ):

        load_order_fulfillment(
            db_connection,
            valid_core,
        )

    # The original target fact must not be overwritten.

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT customer_id
            FROM warehouse.fact_order_fulfillment
            WHERE order_id = %s;
            """,
            (1001,),
        )

        assert cursor.fetchone()[0] == 101


@requires_database
def test_order_fact_without_dimensions_rejected(
    db_connection,
    valid_core,
):

    # This test requires the current pre-ETL database state:
    # seven unknown dimension members and no known members.

    with pytest.raises(
        DimensionLoadError,
        match="unresolved dimension business key",
    ):

        load_order_fulfillment(
            db_connection,
            valid_core,
        )


@requires_database
def test_order_fact_transaction_rollback(
    db_connection,
    valid_core,
):

    before = read_order_fact_keys(
        db_connection
    )

    load_dimensions(
        db_connection,
        valid_core,
    )

    load_order_fulfillment(
        db_connection,
        valid_core,
    )

    loaded = read_order_fact_keys(
        db_connection
    )

    assert len(loaded) == len(before) + 2

    db_connection.rollback()

    after = read_order_fact_keys(
        db_connection
    )

    assert before == after