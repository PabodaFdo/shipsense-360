"""Tests for ShipSense 360 order item fact loading."""

import os

import pytest

from src.warehouse.connection import get_connection

from src.warehouse.dimension_loader import (
    DimensionLoadError,
    load_dimensions,
)

from src.warehouse.fact_loader import (
    FactLoadError,
    load_order_fulfillment,
)

from src.warehouse.item_fact_loader import (
    ITEM_FACT_COLUMNS,
    build_item_fact_rows,
    load_order_items,
    read_item_fact_keys,
    verify_item_relationships,
    verify_item_source_values,
)

from test_fact_loader import valid_core


requires_database = pytest.mark.skipif(
    os.getenv("SHIPSENSE_RUN_DB_TESTS") != "1",
    reason="PostgreSQL integration tests are opt-in.",
)


@pytest.fixture
def parent_keys():
    """Provide synthetic parent-order dimension mappings."""

    return {
        1001: (11, 12, 13, 14, 15, 16, 18),
        1002: (11, 12, 13, 14, 15, 17, 18),
    }


@pytest.fixture
def product_lookups():
    """Provide a synthetic product dimension mapping."""

    return {
        "dim_product": {
            (10,): 30,
        }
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


def test_item_fact_row_mapping(
    valid_core,
    parent_keys,
    product_lookups,
):

    rows = list(
        build_item_fact_rows(
            valid_core.order_items,
            parent_keys,
            product_lookups,
        )
    )

    assert len(rows) == 3

    assert len(ITEM_FACT_COLUMNS) == 18

    assert len(rows[0]) == 18

    assert rows[0] == (
        5001,
        1001,
        30,
        11,
        12,
        13,
        14,
        15,
        16,
        18,
        2,
        149.99,
        299.98,
        20.00,
        279.98,
        -10.50,
        0.066671,
        -0.0375,
    )

    first = dict(
        zip(ITEM_FACT_COLUMNS, rows[0])
    )

    second = dict(
        zip(ITEM_FACT_COLUMNS, rows[1])
    )

    third = dict(
        zip(ITEM_FACT_COLUMNS, rows[2])
    )

    assert first["order_id"] == second["order_id"]

    assert first["destination_key"] == (
        second["destination_key"]
    )

    assert first["fulfillment_outcome_key"] == 16

    assert third["fulfillment_outcome_key"] == 17

    assert first["recorded_item_profit"] == -10.50

    assert first["reported_profit_ratio"] == -0.0375


@pytest.mark.parametrize(
    "problem",
    ["missing", "unknown"],
)
def test_invalid_product_reference(
    valid_core,
    parent_keys,
    product_lookups,
    problem,
):

    if problem == "missing":

        product_lookups["dim_product"].clear()

    else:

        product_lookups["dim_product"][(10,)] = 0

    with pytest.raises(
        DimensionLoadError,
        match="unresolved dimension business key",
    ):

        list(
            build_item_fact_rows(
                valid_core.order_items,
                parent_keys,
                product_lookups,
            )
        )


@pytest.mark.parametrize(
    "problem, expected_message",
    [
        (
            "missing",
            "Missing parent order for item",
        ),
        (
            "unknown",
            "Invalid parent dimension keys",
        ),
    ],
)
def test_invalid_parent_reference(
    valid_core,
    parent_keys,
    product_lookups,
    problem,
    expected_message,
):

    if problem == "missing":

        parent_keys.pop(1001)

    else:

        parent_keys[1001] = (
            0, 12, 13, 14, 15, 16, 18
        )

    with pytest.raises(
        FactLoadError,
        match=expected_message,
    ):

        list(
            build_item_fact_rows(
                valid_core.order_items,
                parent_keys,
                product_lookups,
            )
        )


def load_test_parents(
    connection,
    core,
):
    """Load dimensions and parent order facts for testing."""

    load_dimensions(
        connection,
        core,
    )

    load_order_fulfillment(
        connection,
        core,
    )


@requires_database
def test_item_fact_loading_and_repeatability(
    db_connection,
    valid_core,
):

    load_test_parents(
        db_connection,
        valid_core,
    )

    first = load_order_items(
        db_connection,
        valid_core,
    )

    assert first.source_rows == 3

    assert first.inserted_rows == 3

    assert first.existing_rows == 0

    first_keys = read_item_fact_keys(
        db_connection
    )

    verify_item_relationships(
        db_connection
    )

    assert verify_item_source_values(
        db_connection,
        valid_core.order_items,
    ) == 3

    second = load_order_items(
        db_connection,
        valid_core,
    )

    second_keys = read_item_fact_keys(
        db_connection
    )

    assert second.inserted_rows == 0

    assert second.existing_rows == 3

    assert second.total_rows == first.total_rows

    assert first_keys == second_keys

    assert set(first_keys) == {
        5001, 5002, 5003
    }

    assert all(
        key > 0
        for key in first_keys.values()
    )

    assert len(set(first_keys.values())) == 3


@requires_database
def test_item_loading_without_parent_facts(
    db_connection,
    valid_core,
):

    load_dimensions(
        db_connection,
        valid_core,
    )

    with pytest.raises(
        FactLoadError,
        match="Missing parent order facts",
    ):

        load_order_items(
            db_connection,
            valid_core,
        )


@requires_database
def test_parent_fact_conflict_rejected(
    db_connection,
    valid_core,
):

    load_test_parents(
        db_connection,
        valid_core,
    )

    # Core parent values no longer match the stored parent fact.

    valid_core.orders.loc[
        0,
        "customer_id",
    ] = 999999

    with pytest.raises(
        FactLoadError,
        match="Parent order fact differs",
    ):

        load_order_items(
            db_connection,
            valid_core,
        )


@requires_database
def test_conflicting_existing_item_rejected(
    db_connection,
    valid_core,
):

    load_test_parents(
        db_connection,
        valid_core,
    )

    load_order_items(
        db_connection,
        valid_core,
    )

    valid_core.order_items.loc[
        0,
        "recorded_item_profit",
    ] = -11.50

    with pytest.raises(
        FactLoadError,
        match="conflicting target records",
    ):

        load_order_items(
            db_connection,
            valid_core,
        )

    # The original recorded profit must remain unchanged.

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT recorded_item_profit
            FROM warehouse.fact_order_item
            WHERE order_item_id = %s;
            """,
            (5001,),
        )

        assert cursor.fetchone()[0] == -10.50


@requires_database
def test_shared_dimension_mismatch_detected(
    db_connection,
    valid_core,
):

    load_test_parents(
        db_connection,
        valid_core,
    )

    load_order_items(
        db_connection,
        valid_core,
    )

    # Both dates exist, but the order date becomes inconsistent
    # with the corresponding parent order.

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE warehouse.fact_order_item
            SET order_date_key = shipping_date_key
            WHERE order_item_id = %s;
            """,
            (5001,),
        )

    with pytest.raises(
        FactLoadError,
        match="invalid parent or dimension relationships",
    ):

        verify_item_relationships(
            db_connection
        )


@requires_database
def test_exact_financial_mismatch_detected(
    db_connection,
    valid_core,
):

    load_test_parents(
        db_connection,
        valid_core,
    )

    load_order_items(
        db_connection,
        valid_core,
    )

    # Introduce a valid but incorrect financial amount.

    with db_connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE warehouse.fact_order_item
            SET recorded_item_profit =
                recorded_item_profit - 0.001
            WHERE order_item_id = %s;
            """,
            (5001,),
        )

    with pytest.raises(
        FactLoadError,
        match="Exact core-to-item fact",
    ):

        verify_item_source_values(
            db_connection,
            valid_core.order_items,
        )


@requires_database
def test_item_fact_transaction_rollback(
    db_connection,
    valid_core,
):

    before = read_item_fact_keys(
        db_connection
    )

    load_test_parents(
        db_connection,
        valid_core,
    )

    load_order_items(
        db_connection,
        valid_core,
    )

    loaded = read_item_fact_keys(
        db_connection
    )

    assert len(loaded) == len(before) + 3

    db_connection.rollback()

    after = read_item_fact_keys(
        db_connection
    )

    assert before == after