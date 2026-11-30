-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/facts/05_create_fact_tables.sql
-- Purpose: Create the two central warehouse fact tables.
-- Target database: shipsense360
-- ============================================================

BEGIN;

-- Prevent accidental execution in the wrong database.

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
-- 1. ORDER FULFILLMENT FACT
-- Grain: One row per unique order.
-- ============================================================

CREATE TABLE IF NOT EXISTS warehouse.fact_order_fulfillment (

    -- Warehouse surrogate primary key.

    order_key BIGINT
        GENERATED ALWAYS AS IDENTITY,

    -- Original business identifiers.

    order_id BIGINT NOT NULL,

    customer_id BIGINT NOT NULL,

    -- Conformed dimension foreign keys.

    order_date_key INTEGER NOT NULL,

    shipping_date_key INTEGER NOT NULL,

    shipping_mode_key INTEGER NOT NULL,

    destination_key INTEGER NOT NULL,

    customer_segment_key INTEGER NOT NULL,

    fulfillment_outcome_key INTEGER NOT NULL,

    order_status_key INTEGER NOT NULL,

    -- Original source timestamps.
    -- Source timezone is unspecified.

    order_datetime TIMESTAMP WITHOUT TIME ZONE NOT NULL,

    shipping_datetime TIMESTAMP WITHOUT TIME ZONE NOT NULL,

    -- Order-level measures.

    order_count SMALLINT NOT NULL DEFAULT 1,

    actual_shipping_calendar_days BIGINT NOT NULL,

    scheduled_shipping_days BIGINT NOT NULL,

    shipping_days_difference BIGINT NOT NULL,

    late_delivery_risk_source SMALLINT NOT NULL,

    is_shipping_cancelled BOOLEAN NOT NULL,

    -- Primary and business keys.

    CONSTRAINT pk_fact_order_fulfillment
        PRIMARY KEY (order_key),

    CONSTRAINT uq_fact_order_id
        UNIQUE (order_id),

    -- Dimension relationships.

    CONSTRAINT fk_fulfillment_order_date
        FOREIGN KEY (order_date_key)
        REFERENCES warehouse.dim_date (date_key),

    CONSTRAINT fk_fulfillment_shipping_date
        FOREIGN KEY (shipping_date_key)
        REFERENCES warehouse.dim_date (date_key),

    CONSTRAINT fk_fulfillment_shipping_mode
        FOREIGN KEY (shipping_mode_key)
        REFERENCES warehouse.dim_shipping_mode (shipping_mode_key),

    CONSTRAINT fk_fulfillment_destination
        FOREIGN KEY (destination_key)
        REFERENCES warehouse.dim_destination (destination_key),

    CONSTRAINT fk_fulfillment_customer_segment
        FOREIGN KEY (customer_segment_key)
        REFERENCES warehouse.dim_customer_segment (customer_segment_key),

    CONSTRAINT fk_fulfillment_outcome
        FOREIGN KEY (fulfillment_outcome_key)
        REFERENCES warehouse.dim_fulfillment_outcome (
            fulfillment_outcome_key
        ),

    CONSTRAINT fk_fulfillment_order_status
        FOREIGN KEY (order_status_key)
        REFERENCES warehouse.dim_order_status (order_status_key),

    -- Measure validation.

    CONSTRAINT chk_fulfillment_order_count
        CHECK (order_count = 1),

    CONSTRAINT chk_actual_shipping_days
        CHECK (actual_shipping_calendar_days >= 0),

    CONSTRAINT chk_scheduled_shipping_days
        CHECK (scheduled_shipping_days >= 0),

    CONSTRAINT chk_shipping_days_difference
        CHECK (
            shipping_days_difference =
            actual_shipping_calendar_days
            - scheduled_shipping_days
        ),

    CONSTRAINT chk_late_delivery_risk
        CHECK (late_delivery_risk_source IN (0, 1)),

    -- Cancelled shipments cannot carry a positive late label
    -- under the observed source outcome definition.

    CONSTRAINT chk_cancelled_late_indicator
        CHECK (
            NOT is_shipping_cancelled
            OR late_delivery_risk_source = 0
        )

);

COMMENT ON TABLE warehouse.fact_order_fulfillment IS
    'Order-level fact containing one record per unique source order.';

COMMENT ON COLUMN
    warehouse.fact_order_fulfillment.shipping_datetime IS
    'Source shipment timestamp, not confirmed final customer receipt.';

COMMENT ON COLUMN
    warehouse.fact_order_fulfillment.actual_shipping_calendar_days IS
    'Recorded shipping duration based on calendar-day differences.';

COMMENT ON COLUMN
    warehouse.fact_order_fulfillment.late_delivery_risk_source IS
    'Original binary late label. Zero does not imply successful delivery.';


-- ============================================================
-- 2. ORDER ITEM FACT
-- Grain: One row per unique order item.
-- ============================================================

CREATE TABLE IF NOT EXISTS warehouse.fact_order_item (

    -- Warehouse surrogate primary key.

    order_item_key BIGINT
        GENERATED ALWAYS AS IDENTITY,

    -- Original business identifiers.

    order_item_id BIGINT NOT NULL,

    order_id BIGINT NOT NULL,

    -- Product dimension relationship.

    product_key INTEGER NOT NULL,

    -- Conformed dimension foreign keys.

    order_date_key INTEGER NOT NULL,

    shipping_date_key INTEGER NOT NULL,

    shipping_mode_key INTEGER NOT NULL,

    destination_key INTEGER NOT NULL,

    customer_segment_key INTEGER NOT NULL,

    fulfillment_outcome_key INTEGER NOT NULL,

    order_status_key INTEGER NOT NULL,

    -- Quantity measure.

    quantity BIGINT NOT NULL,

    -- Recorded financial amounts.
    -- Preserve the validated core float64 representation.

    recorded_unit_price DOUBLE PRECISION NOT NULL,

    recorded_line_sales DOUBLE PRECISION NOT NULL,

    recorded_discount_amount DOUBLE PRECISION NOT NULL,

    recorded_net_amount DOUBLE PRECISION NOT NULL,

    recorded_item_profit DOUBLE PRECISION NOT NULL,

    -- Published source rates.
    -- These must not replace recorded financial amounts.

    reported_discount_rate DOUBLE PRECISION NOT NULL,

    reported_profit_ratio DOUBLE PRECISION NOT NULL,

    -- Primary and business keys.

    CONSTRAINT pk_fact_order_item
        PRIMARY KEY (order_item_key),

    CONSTRAINT uq_fact_order_item_id
        UNIQUE (order_item_id),

    -- Preserve the relationship to the original order.

    CONSTRAINT fk_item_parent_order
        FOREIGN KEY (order_id)
        REFERENCES warehouse.fact_order_fulfillment (order_id),

    -- Dimension relationships.

    CONSTRAINT fk_item_product
        FOREIGN KEY (product_key)
        REFERENCES warehouse.dim_product (product_key),

    CONSTRAINT fk_item_order_date
        FOREIGN KEY (order_date_key)
        REFERENCES warehouse.dim_date (date_key),

    CONSTRAINT fk_item_shipping_date
        FOREIGN KEY (shipping_date_key)
        REFERENCES warehouse.dim_date (date_key),

    CONSTRAINT fk_item_shipping_mode
        FOREIGN KEY (shipping_mode_key)
        REFERENCES warehouse.dim_shipping_mode (shipping_mode_key),

    CONSTRAINT fk_item_destination
        FOREIGN KEY (destination_key)
        REFERENCES warehouse.dim_destination (destination_key),

    CONSTRAINT fk_item_customer_segment
        FOREIGN KEY (customer_segment_key)
        REFERENCES warehouse.dim_customer_segment (customer_segment_key),

    CONSTRAINT fk_item_fulfillment_outcome
        FOREIGN KEY (fulfillment_outcome_key)
        REFERENCES warehouse.dim_fulfillment_outcome (
            fulfillment_outcome_key
        ),

    CONSTRAINT fk_item_order_status
        FOREIGN KEY (order_status_key)
        REFERENCES warehouse.dim_order_status (order_status_key),

    -- Quantity validation.

    CONSTRAINT chk_item_quantity
        CHECK (quantity > 0),

    -- Recorded monetary amount validation.

    CONSTRAINT chk_item_unit_price
        CHECK (recorded_unit_price >= 0),

    CONSTRAINT chk_item_line_sales
        CHECK (recorded_line_sales >= 0),

    CONSTRAINT chk_item_discount_amount
        CHECK (recorded_discount_amount >= 0),

    CONSTRAINT chk_item_net_amount
        CHECK (recorded_net_amount >= 0),

    -- Discount rate is a fractional value.

    CONSTRAINT chk_item_discount_rate
        CHECK (reported_discount_rate BETWEEN 0 AND 1),

    -- Reject NaN and positive/negative infinity.

    CONSTRAINT chk_item_financial_values_finite
        CHECK (
            '-Infinity'::DOUBLE PRECISION < ALL (
                ARRAY[
                    recorded_unit_price,
                    recorded_line_sales,
                    recorded_discount_amount,
                    recorded_net_amount,
                    recorded_item_profit,
                    reported_discount_rate,
                    reported_profit_ratio
                ]
            )
            AND
            'Infinity'::DOUBLE PRECISION > ALL (
                ARRAY[
                    recorded_unit_price,
                    recorded_line_sales,
                    recorded_discount_amount,
                    recorded_net_amount,
                    recorded_item_profit,
                    reported_discount_rate,
                    reported_profit_ratio
                ]
            )
        )

);

COMMENT ON TABLE warehouse.fact_order_item IS
    'Item-level fact containing one record per unique source order item.';

COMMENT ON COLUMN
    warehouse.fact_order_item.recorded_line_sales IS
    'Recorded item sales amount. Do not multiply by quantity again.';

COMMENT ON COLUMN
    warehouse.fact_order_item.recorded_item_profit IS
    'Recorded item-level profit. Negative values are retained.';

COMMENT ON COLUMN
    warehouse.fact_order_item.reported_profit_ratio IS
    'Published source profit ratio. Original calculation remains unverified.';

COMMENT ON COLUMN
    warehouse.fact_order_item.reported_discount_rate IS
    'Published source discount rate, preserved independently of recorded discount amount.';


COMMIT;