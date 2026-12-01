"""Tests for ShipSense 360 dimension loading and key resolution."""

import os

from datetime import date

import pytest

from src.etl.transform import transform_core

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    DimensionLoadError,
    build_dimension_rows,
    get_dimension_lookups,
    load_dimensions,
    read_dimension_state,
    resolve_dimension_key,
)

from test_transformation import make_payload


requires_database = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def valid_core():
    """Create a small synthetic core dataset."""

    first = make_payload(
        order_id="1001",
        item_id="5001",
    )

    second = make_payload(
        order_id="1002",
        item_id="5002",
    )

    first["Days for shipment (scheduled)"] = "4"
    second["Days for shipment (scheduled)"] = "4"

    return transform_core([
        [first],
        [second],
    ])


@pytest.fixture
def db_connection():
    """Provide a database connection with rollback protection."""

    connection = get_connection()

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


def test_distinct_dimension_extraction(valid_core):

    dimensions = build_dimension_rows(valid_core)

    assert len(dimensions) == 7

    assert dimensions["dim_date"][0] == (
        date(2017, 1, 10),
    )

    assert dimensions["dim_date"][-1] == (
        date(2017, 1, 15),
    )

    assert len(dimensions["dim_date"]) == 6

    assert dimensions["dim_shipping_mode"] == [
        ("Standard Class",)
    ]

    assert len(dimensions["dim_destination"]) == 1

    assert len(dimensions["dim_customer_segment"]) == 1

    assert len(dimensions["dim_product"]) == 1

    assert len(dimensions["dim_fulfillment_outcome"]) == 1

    assert len(dimensions["dim_order_status"]) == 1

    # Product names must retain original whitespace.

    assert dimensions["dim_product"][0][1] == (
        " Café Product "
    )


def test_calendar_extension(valid_core):

    dimensions = build_dimension_rows(
        valid_core,
        existing_date_bounds=(
            date(2017, 1, 8),
            date(2017, 1, 17),
        ),
    )

    calendar = dimensions["dim_date"]

    assert calendar[0] == (
        date(2017, 1, 8),
    )

    assert calendar[-1] == (
        date(2017, 1, 17),
    )

    assert len(calendar) == 10


def test_reserved_unknown_key_rejected(valid_core):

    valid_core.orders.loc[
        0,
        "shipping_mode",
    ] = "Unknown"

    with pytest.raises(
        DimensionLoadError,
        match="reserved unknown business key",
    ):

        build_dimension_rows(valid_core)


def test_conflicting_product_attributes(valid_core):

    valid_core.order_items.loc[
        1,
        "product_name",
    ] = "Different product name"

    with pytest.raises(
        DimensionLoadError,
        match="conflicting business-key attributes",
    ):

        build_dimension_rows(valid_core)


def test_unresolved_dimension_key():

    lookups = {
        "dim_shipping_mode": {
            ("Standard Class",): 10,
        }
    }

    assert resolve_dimension_key(
        lookups,
        "dim_shipping_mode",
        "Standard Class",
    ) == 10

    with pytest.raises(
        DimensionLoadError,
        match="unresolved dimension business key",
    ):

        resolve_dimension_key(
            lookups,
            "dim_shipping_mode",
            "Invalid Mode",
        )


@requires_database
def test_dimension_loading_and_repeatability(
    db_connection,
    valid_core,
):

    first = load_dimensions(
        db_connection,
        valid_core,
    )

    first_state = read_dimension_state(
        db_connection
    )

    second = load_dimensions(
        db_connection,
        valid_core,
    )

    second_state = read_dimension_state(
        db_connection
    )

    assert first.counts == second.counts

    assert first.lookups == second.lookups

    assert first_state == second_state

    assert len(first.lookups) == 7

    for members in first.lookups.values():

        assert members

        assert all(
            key > 0
            for key in members.values()
        )

    shipping_mode_key = resolve_dimension_key(
        first.lookups,
        "dim_shipping_mode",
        "Standard Class",
    )

    assert shipping_mode_key > 0

    date_key = resolve_dimension_key(
        first.lookups,
        "dim_date",
        date(2017, 1, 10),
    )

    assert date_key > 0

    destination_key = resolve_dimension_key(
        first.lookups,
        "dim_destination",
        "LATAM",
        "South America",
        "Brazil",
        "Sao Paulo",
        "Sao Paulo",
    )

    assert destination_key > 0

    assert get_dimension_lookups(
        db_connection
    ) == first.lookups


@requires_database
def test_product_scd_type1_update(
    db_connection,
    valid_core,
):

    first = load_dimensions(
        db_connection,
        valid_core,
    )

    original_key = resolve_dimension_key(
        first.lookups,
        "dim_product",
        10,
    )

    # Apply a consistent descriptive attribute change.

    valid_core.order_items["product_name"] = (
        valid_core.order_items["product_name"]
        .str.replace(
            "Café Product",
            "Café Product Updated",
            regex=False,
        )
    )

    second = load_dimensions(
        db_connection,
        valid_core,
    )

    updated_key = resolve_dimension_key(
        second.lookups,
        "dim_product",
        10,
    )

    assert original_key == updated_key

    assert first.counts == second.counts

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                product_key,
                product_name
            FROM warehouse.dim_product
            WHERE product_id = %s;
            """,
            (10,),
        )

        rows = cursor.fetchall()

    assert rows == [
        (
            original_key,
            " Café Product Updated ",
        )
    ]


@requires_database
def test_corrupted_unknown_member_rejected(
    db_connection,
    valid_core,
):

    # Temporarily corrupt an unknown member inside the test transaction.

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE warehouse.dim_shipping_mode
            SET shipping_mode = 'Invalid Test Unknown'
            WHERE shipping_mode_key = 0;
            """
        )

    with pytest.raises(
        DimensionLoadError,
        match="invalid unknown member",
    ):

        load_dimensions(
            db_connection,
            valid_core,
        )


@requires_database
def test_dimension_transaction_rollback(
    db_connection,
    valid_core,
):

    before = read_dimension_state(
        db_connection
    )

    load_dimensions(
        db_connection,
        valid_core,
    )

    db_connection.rollback()

    after = read_dimension_state(
        db_connection
    )

    assert before == after