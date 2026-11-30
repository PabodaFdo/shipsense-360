-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/facts/06_create_indexes.sql
-- Purpose: Create supporting indexes for analytical queries.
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


-- ============================================================
-- 1. ORDER FULFILLMENT FACT INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_fulfillment_order_date
    ON warehouse.fact_order_fulfillment (
        order_date_key
    );

CREATE INDEX IF NOT EXISTS idx_fulfillment_shipping_date
    ON warehouse.fact_order_fulfillment (
        shipping_date_key
    );

CREATE INDEX IF NOT EXISTS idx_fulfillment_destination
    ON warehouse.fact_order_fulfillment (
        destination_key
    );


-- ============================================================
-- 2. ORDER ITEM FACT INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_item_order_id
    ON warehouse.fact_order_item (
        order_id
    );

CREATE INDEX IF NOT EXISTS idx_item_product
    ON warehouse.fact_order_item (
        product_key
    );

CREATE INDEX IF NOT EXISTS idx_item_order_date
    ON warehouse.fact_order_item (
        order_date_key
    );

CREATE INDEX IF NOT EXISTS idx_item_shipping_date
    ON warehouse.fact_order_item (
        shipping_date_key
    );

CREATE INDEX IF NOT EXISTS idx_item_destination
    ON warehouse.fact_order_item (
        destination_key
    );


COMMIT;