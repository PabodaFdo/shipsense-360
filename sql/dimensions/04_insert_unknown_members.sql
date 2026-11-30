-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/dimensions/04_insert_unknown_members.sql
-- Purpose: Initialize reserved unknown dimension members.
-- Target database: shipsense360
-- ============================================================

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION
            'Incorrect database: %. Expected shipsense360.',
            current_database();
    END IF;
END;
$$;


-- 1. Unknown date

INSERT INTO warehouse.dim_date (
    date_key,
    full_date
)
VALUES (
    0,
    NULL
)
ON CONFLICT (date_key) DO NOTHING;


-- 2. Unknown shipping mode

INSERT INTO warehouse.dim_shipping_mode (
    shipping_mode_key,
    shipping_mode
)
VALUES (
    0,
    'Unknown'
)
ON CONFLICT (shipping_mode_key) DO NOTHING;


-- 3. Unknown destination

INSERT INTO warehouse.dim_destination (
    destination_key,
    market,
    order_region,
    order_country,
    order_state,
    order_city
)
VALUES (
    0,
    'Unknown',
    'Unknown',
    'Unknown',
    'Unknown',
    'Unknown'
)
ON CONFLICT (destination_key) DO NOTHING;


-- 4. Unknown customer segment

INSERT INTO warehouse.dim_customer_segment (
    customer_segment_key,
    customer_segment
)
VALUES (
    0,
    'Unknown'
)
ON CONFLICT (customer_segment_key) DO NOTHING;


-- 5. Unknown product

INSERT INTO warehouse.dim_product (
    product_key,
    product_id,
    product_name,
    category_id,
    category_name,
    department_id,
    department_name
)
VALUES (
    0,
    NULL,
    'Unknown',
    NULL,
    'Unknown',
    NULL,
    'Unknown'
)
ON CONFLICT (product_key) DO NOTHING;


-- 6. Unknown fulfillment outcome

INSERT INTO warehouse.dim_fulfillment_outcome (
    fulfillment_outcome_key,
    delivery_status_source
)
VALUES (
    0,
    'Unknown'
)
ON CONFLICT (fulfillment_outcome_key) DO NOTHING;


-- 7. Unknown order status

INSERT INTO warehouse.dim_order_status (
    order_status_key,
    order_status_source
)
VALUES (
    0,
    'Unknown'
)
ON CONFLICT (order_status_key) DO NOTHING;


COMMIT;