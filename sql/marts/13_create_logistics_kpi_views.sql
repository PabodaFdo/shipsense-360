-- ShipSense 360 | Phase 5.3B | Aggregated logistics reporting views
-- Requires 11_create_logistics_order_base.sql and its validated KPI components.
-- Target: shipsense360. Standard views; no warehouse rows are changed.
-- Rates are percentages (0-100), rounded to 4 decimals; averages to 6.
-- Rollups must use counts and duration sums, not displayed rates/averages.
-- Run with psql -v ON_ERROR_STOP=1.
BEGIN;
DO $guard$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
END;
$guard$;

-- Grain: One row for all orders, including an empty source population.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_overall AS
WITH components AS (
    SELECT
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_overall IS
    'One row for all orders, including an empty source population. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed shipping mode key and label.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_shipping_mode AS
WITH components AS (
    SELECT
        shipping_mode_key,
        shipping_mode,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY shipping_mode_key, shipping_mode
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_shipping_mode IS
    'One row per observed shipping mode key and label. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed order month; NULL date bucket retained if present. No calendar scaffold.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_monthly AS
WITH components AS (
    SELECT
        order_month_start,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY order_month_start
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_monthly IS
    'One row per observed order month; NULL date bucket retained if present. No calendar scaffold. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed market.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_market AS
WITH components AS (
    SELECT
        market,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY market
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_market IS
    'One row per observed market. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed market and region.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_region AS
WITH components AS (
    SELECT
        market,
        order_region,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY market, order_region
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_region IS
    'One row per observed market and region. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed customer segment key and label.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_customer_segment AS
WITH components AS (
    SELECT
        customer_segment_key,
        customer_segment,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY customer_segment_key, customer_segment
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_customer_segment IS
    'One row per observed customer segment key and label. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

-- Grain: One row per observed market, region and shipping mode.
CREATE OR REPLACE VIEW mart.vw_logistics_kpi_region_mode AS
WITH components AS (
    SELECT
        market,
        order_region,
        shipping_mode_key,
        shipping_mode,
        COALESCE(SUM(order_count), 0) AS total_orders,
        COALESCE(SUM(eligible_order_count), 0) AS eligible_orders,
        COALESCE(SUM(late_order_count), 0) AS late_orders,
        COALESCE(SUM(on_schedule_order_count), 0) AS on_schedule_orders,
        COALESCE(SUM(early_order_count), 0) AS early_orders,
        COALESCE(SUM(cancelled_order_count), 0) AS cancelled_orders,
        COALESCE(SUM(consistent_cancelled_order_count), 0) AS consistent_cancelled_orders,
        COALESCE(SUM(unknown_outcome_order_count), 0) AS unknown_outcome_orders,
        COALESCE(SUM(conflicting_outcome_order_count), 0) AS conflicting_outcome_orders,
        SUM(eligible_actual_shipping_days) AS total_actual_shipping_days,
        SUM(eligible_scheduled_shipping_days) AS total_scheduled_shipping_days,
        SUM(eligible_shipping_days_difference) AS total_shipping_days_difference
    FROM mart.vw_logistics_order_base
    GROUP BY market, order_region, shipping_mode_key, shipping_mode
)
SELECT
    components.*,
    round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
    round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
    round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
    round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
    round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
    round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
    round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
FROM components;
COMMENT ON VIEW mart.vw_logistics_kpi_region_mode IS
    'One row per observed market, region and shipping mode. Default date basis is order date. Recompute ratios using additive components; do not average subgroup rates.';

COMMIT;
