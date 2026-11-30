-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/tests/07_validate_warehouse_structure.sql
-- Purpose: Structural and behavioral integrity testing.
-- Target database: shipsense360
-- ============================================================

BEGIN;

-- ============================================================
-- 1. DATABASE AND STRUCTURAL VALIDATION
-- ============================================================

DO $$
DECLARE
    table_count INTEGER;
    fulfillment_fk_count INTEGER;
    item_fk_count INTEGER;
    index_count INTEGER;
    dimension_record RECORD;
    member_count BIGINT;
    unknown_count BIGINT;
BEGIN

    -- Verify the target database.

    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect target database';
    END IF;

    -- Verify warehouse table count.

    SELECT COUNT(*)
    INTO table_count
    FROM information_schema.tables
    WHERE table_schema = 'warehouse'
      AND table_type = 'BASE TABLE';

    IF table_count <> 9 THEN
        RAISE EXCEPTION
            'Expected 9 warehouse tables, found %',
            table_count;
    END IF;

    RAISE NOTICE 'PASS: Warehouse table count = 9';


    -- Verify fulfillment foreign keys.

    SELECT COUNT(*)
    INTO fulfillment_fk_count
    FROM information_schema.table_constraints
    WHERE table_schema = 'warehouse'
      AND table_name = 'fact_order_fulfillment'
      AND constraint_type = 'FOREIGN KEY';

    IF fulfillment_fk_count <> 7 THEN
        RAISE EXCEPTION
            'Incorrect fulfillment foreign-key count';
    END IF;

    RAISE NOTICE 'PASS: Fulfillment foreign keys = 7';


    -- Verify item foreign keys.

    SELECT COUNT(*)
    INTO item_fk_count
    FROM information_schema.table_constraints
    WHERE table_schema = 'warehouse'
      AND table_name = 'fact_order_item'
      AND constraint_type = 'FOREIGN KEY';

    IF item_fk_count <> 9 THEN
        RAISE EXCEPTION
            'Incorrect item foreign-key count';
    END IF;

    RAISE NOTICE 'PASS: Item foreign keys = 9';


    -- Verify fact indexes.

    SELECT COUNT(*)
    INTO index_count
    FROM pg_indexes
    WHERE schemaname = 'warehouse'
      AND tablename IN (
          'fact_order_fulfillment',
          'fact_order_item'
      );

    IF index_count <> 12 THEN
        RAISE EXCEPTION
            'Expected 12 fact indexes, found %',
            index_count;
    END IF;

    RAISE NOTICE 'PASS: Fact indexes = 12';


    -- Verify all seven unknown members.

    FOR dimension_record IN

        SELECT *
        FROM (
            VALUES
                ('dim_date', 'date_key'),
                ('dim_shipping_mode', 'shipping_mode_key'),
                ('dim_destination', 'destination_key'),
                ('dim_customer_segment', 'customer_segment_key'),
                ('dim_product', 'product_key'),
                ('dim_fulfillment_outcome', 'fulfillment_outcome_key'),
                ('dim_order_status', 'order_status_key')
        ) AS dimensions(table_name, key_name)

    LOOP

        EXECUTE format(
            'SELECT COUNT(*),
                    COUNT(*) FILTER (WHERE %I = 0)
             FROM warehouse.%I',
            dimension_record.key_name,
            dimension_record.table_name
        )
        INTO member_count, unknown_count;

        IF member_count <> 1 OR unknown_count <> 1 THEN
            RAISE EXCEPTION
                'Incorrect initial dimension state: %',
                dimension_record.table_name;
        END IF;

        RAISE NOTICE
            'PASS: % contains one unknown member',
            dimension_record.table_name;

    END LOOP;


    -- This test suite is intended for the
    -- empty Phase 3 warehouse before ETL loading.

    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment
    )
    OR EXISTS (
        SELECT 1 FROM warehouse.fact_order_item
    )
    OR EXISTS (
        SELECT 1 FROM audit.etl_batch
    )
    OR EXISTS (
        SELECT 1 FROM staging.dataco_raw
    )
    THEN
        RAISE EXCEPTION
            'Expected empty facts, audit and staging tables';
    END IF;

    RAISE NOTICE 'PASS: Initial database state verified';

END;
$$;


-- ============================================================
-- 2. POSITIVE TESTING
-- Insert synthetic valid records.
-- Explicit test keys avoid advancing identity sequences.
-- ============================================================

-- Test generated date attributes.

INSERT INTO warehouse.dim_date (
    date_key,
    full_date
)
VALUES (
    900000001,
    DATE '2017-12-25'
);


-- Verify generated calendar values.

DO $$
BEGIN

    IF NOT EXISTS (
        SELECT 1
        FROM warehouse.dim_date
        WHERE date_key = 900000001
          AND calendar_year = 2017
          AND calendar_quarter = 4
          AND calendar_month = 12
          AND day_of_month = 25
          AND iso_day_of_week = 1
          AND is_weekend = FALSE
    )
    THEN
        RAISE EXCEPTION
            'Generated calendar attributes are incorrect';
    END IF;

    RAISE NOTICE 'PASS: Generated calendar attributes';

END;
$$;


-- Insert a temporary ingestion batch.

INSERT INTO audit.etl_batch (
    batch_id,
    source_filename,
    source_sha256
)
OVERRIDING SYSTEM VALUE
VALUES (
    900000001,
    'synthetic_test.csv',
    REPEAT('a', 64)
);


-- Insert a temporary staging record.

INSERT INTO staging.dataco_raw (
    batch_id,
    source_row_number,
    source_payload
)
VALUES (
    900000001,
    1,
    '{"test": "synthetic record"}'::JSONB
);


-- Insert two valid synthetic orders.

INSERT INTO warehouse.fact_order_fulfillment (
    order_key,
    order_id,
    customer_id,
    order_date_key,
    shipping_date_key,
    shipping_mode_key,
    destination_key,
    customer_segment_key,
    fulfillment_outcome_key,
    order_status_key,
    order_datetime,
    shipping_datetime,
    order_count,
    actual_shipping_calendar_days,
    scheduled_shipping_days,
    shipping_days_difference,
    late_delivery_risk_source,
    is_shipping_cancelled
)
OVERRIDING SYSTEM VALUE
VALUES
(
    900000001,
    900000001,
    900000001,
    900000001,
    900000001,
    0, 0, 0, 0, 0,
    '2017-12-25 08:00:00',
    '2017-12-25 12:00:00',
    1, 0, 0, 0, 0, FALSE
),
(
    900000002,
    900000002,
    900000001,
    900000001,
    900000001,
    0, 0, 0, 0, 0,
    '2017-12-25 09:00:00',
    '2017-12-25 14:00:00',
    1, 0, 0, 0, 0, FALSE
);


-- Insert two valid synthetic order items.
-- Negative recorded profit is intentionally included.

INSERT INTO warehouse.fact_order_item (
    order_item_key,
    order_item_id,
    order_id,
    product_key,
    order_date_key,
    shipping_date_key,
    shipping_mode_key,
    destination_key,
    customer_segment_key,
    fulfillment_outcome_key,
    order_status_key,
    quantity,
    recorded_unit_price,
    recorded_line_sales,
    recorded_discount_amount,
    recorded_net_amount,
    recorded_item_profit,
    reported_discount_rate,
    reported_profit_ratio
)
OVERRIDING SYSTEM VALUE
VALUES
(
    900000001,
    900000001,
    900000001,
    0,
    900000001,
    900000001,
    0, 0, 0, 0, 0,
    2,
    100.0,
    200.0,
    10.0,
    190.0,
    -20.0,
    0.05,
    -0.10
),
(
    900000002,
    900000002,
    900000001,
    0,
    900000001,
    900000001,
    0, 0, 0, 0, 0,
    1,
    50.0,
    50.0,
    0.0,
    50.0,
    10.0,
    0.0,
    0.20
);


DO $$
BEGIN

    RAISE NOTICE 'PASS: Valid staging and audit records accepted';
    RAISE NOTICE 'PASS: Valid order records accepted';
    RAISE NOTICE 'PASS: Valid order-item records accepted';
    RAISE NOTICE 'PASS: Negative financial values accepted';

END;
$$;


-- ============================================================
-- 3. NEGATIVE TESTING
-- Each test must fail with the expected constraint.
-- ============================================================

DO $test$

DECLARE

    test_case RECORD;
    violated_constraint TEXT;
    passed_tests INTEGER := 0;

BEGIN

    FOR test_case IN

        SELECT *
        FROM (
            VALUES

            -- Test 01: Duplicate order business identifier.

            (
                'Duplicate order ID',
                $sql$
                UPDATE warehouse.fact_order_fulfillment
                SET order_id = 900000001
                WHERE order_key = 900000002
                $sql$,
                'uq_fact_order_id'
            ),

            -- Test 02: Duplicate order-item business identifier.

            (
                'Duplicate order-item ID',
                $sql$
                UPDATE warehouse.fact_order_item
                SET order_item_id = 900000001
                WHERE order_item_key = 900000002
                $sql$,
                'uq_fact_order_item_id'
            ),

            -- Test 03: Missing parent order.

            (
                'Invalid parent order',
                $sql$
                UPDATE warehouse.fact_order_item
                SET order_id = -1
                WHERE order_item_key = 900000001
                $sql$,
                'fk_item_parent_order'
            ),

            -- Test 04: Missing dimension member.

            (
                'Invalid product foreign key',
                $sql$
                UPDATE warehouse.fact_order_item
                SET product_key = -1
                WHERE order_item_key = 900000001
                $sql$,
                'fk_item_product'
            ),

            -- Test 05: Invalid quantity.

            (
                'Zero item quantity',
                $sql$
                UPDATE warehouse.fact_order_item
                SET quantity = 0
                WHERE order_item_key = 900000001
                $sql$,
                'chk_item_quantity'
            ),

            -- Test 06: Incorrect shipping difference.

            (
                'Incorrect shipping difference',
                $sql$
                UPDATE warehouse.fact_order_fulfillment
                SET shipping_days_difference = 5
                WHERE order_key = 900000001
                $sql$,
                'chk_shipping_days_difference'
            ),

            -- Test 07: Invalid binary late indicator.

            (
                'Invalid late indicator',
                $sql$
                UPDATE warehouse.fact_order_fulfillment
                SET late_delivery_risk_source = 2
                WHERE order_key = 900000001
                $sql$,
                'chk_late_delivery_risk'
            ),

            -- Test 08: Cancelled order with a positive late label.

            (
                'Cancelled order with late label',
                $sql$
                UPDATE warehouse.fact_order_fulfillment
                SET is_shipping_cancelled = TRUE,
                    late_delivery_risk_source = 1
                WHERE order_key = 900000001
                $sql$,
                'chk_cancelled_late_indicator'
            ),

            -- Test 09: Negative sales.

            (
                'Negative recorded sales',
                $sql$
                UPDATE warehouse.fact_order_item
                SET recorded_line_sales = -100
                WHERE order_item_key = 900000001
                $sql$,
                'chk_item_line_sales'
            ),

            -- Test 10: NaN financial value.

            (
                'NaN financial value',
                $sql$
                UPDATE warehouse.fact_order_item
                SET recorded_item_profit =
                    'NaN'::DOUBLE PRECISION
                WHERE order_item_key = 900000001
                $sql$,
                'chk_item_financial_values_finite'
            ),

            -- Test 11: Infinite financial value.

            (
                'Infinite financial value',
                $sql$
                UPDATE warehouse.fact_order_item
                SET recorded_item_profit =
                    'Infinity'::DOUBLE PRECISION
                WHERE order_item_key = 900000001
                $sql$,
                'chk_item_financial_values_finite'
            ),

            -- Test 12: Invalid discount rate.

            (
                'Invalid discount rate',
                $sql$
                UPDATE warehouse.fact_order_item
                SET reported_discount_rate = 1.5
                WHERE order_item_key = 900000001
                $sql$,
                'chk_item_discount_rate'
            ),

            -- Test 13: Duplicate dimension business key.

            (
                'Duplicate calendar date',
                $sql$
                INSERT INTO warehouse.dim_date (
                    date_key,
                    full_date
                )
                VALUES (
                    900000002,
                    DATE '2017-12-25'
                )
                $sql$,
                'uq_dim_date'
            ),

            -- Test 14: Invalid source checksum.

            (
                'Invalid source checksum',
                $sql$
                UPDATE audit.etl_batch
                SET source_sha256 = 'invalid'
                WHERE batch_id = 900000001
                $sql$,
                'chk_batch_checksum'
            ),

            -- Test 15: Staging record without a valid batch.

            (
                'Orphan staging record',
                $sql$
                UPDATE staging.dataco_raw
                SET batch_id = -1
                WHERE batch_id = 900000001
                  AND source_row_number = 1
                $sql$,
                'fk_dataco_raw_batch'
            ),

            -- Test 16: Invalid JSON payload.

            (
                'Invalid staging JSON payload',
                $sql$
                UPDATE staging.dataco_raw
                SET source_payload = '[]'::JSONB
                WHERE batch_id = 900000001
                  AND source_row_number = 1
                $sql$,
                'chk_dataco_payload'
            ),

            -- Test 17: Duplicate source record within a batch.

            (
                'Duplicate staging record',
                $sql$
                INSERT INTO staging.dataco_raw (
                    batch_id,
                    source_row_number,
                    source_payload
                )
                VALUES (
                    900000001,
                    1,
                    '{"test": "duplicate"}'::JSONB
                )
                $sql$,
                'pk_dataco_raw'
            )

        ) AS tests (
            test_name,
            test_sql,
            expected_constraint
        )

    LOOP

        BEGIN

            -- Attempt the invalid operation.

            EXECUTE test_case.test_sql;

            -- If execution succeeds, the test has failed.

            RAISE EXCEPTION
                'FAIL: % was unexpectedly accepted',
                test_case.test_name;

        EXCEPTION

            WHEN integrity_constraint_violation THEN

                -- Identify the exact constraint
                -- responsible for the rejection.

                GET STACKED DIAGNOSTICS
                    violated_constraint = CONSTRAINT_NAME;

                IF violated_constraint IS DISTINCT FROM
                   test_case.expected_constraint
                THEN
                    RAISE EXCEPTION
                        'FAIL: % rejected by %, expected %',
                        test_case.test_name,
                        violated_constraint,
                        test_case.expected_constraint;
                END IF;

                passed_tests := passed_tests + 1;

                RAISE NOTICE
                    'PASS: % rejected by %',
                    test_case.test_name,
                    violated_constraint;

        END;

    END LOOP;


    IF passed_tests <> 17 THEN
        RAISE EXCEPTION
            'Expected 17 negative tests, passed %',
            passed_tests;
    END IF;

    RAISE NOTICE
        'NEGATIVE TEST SUMMARY: % of 17 passed',
        passed_tests;

END;

$test$;


-- ============================================================
-- 4. ROLLBACK ALL SYNTHETIC TEST RECORDS
-- ============================================================

ROLLBACK;


-- ============================================================
-- 5. VERIFY POST-TEST DATABASE STATE
-- ============================================================

DO $$
BEGIN

    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment
    )
    OR EXISTS (
        SELECT 1 FROM warehouse.fact_order_item
    )
    OR EXISTS (
        SELECT 1 FROM audit.etl_batch
    )
    OR EXISTS (
        SELECT 1 FROM staging.dataco_raw
    )
    OR (
        SELECT COUNT(*) FROM warehouse.dim_date
    ) <> 1
    OR NOT EXISTS (
        SELECT 1
        FROM warehouse.dim_date
        WHERE date_key = 0
          AND full_date IS NULL
    )
    THEN
        RAISE EXCEPTION
            'FAIL: Original database state not restored';
    END IF;

    RAISE NOTICE
        'PASS: All synthetic test records rolled back';

    RAISE NOTICE
        'OVERALL WAREHOUSE VALIDATION: PASS';

END;
$$;