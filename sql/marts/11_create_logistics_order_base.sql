-- ShipSense 360 | Phase 5.3A | Logistics order-grain base view
-- Target database: shipsense360. Requires the validated Phase 4 warehouse.
-- KPI contract: docs/data_dictionary/business_kpi_dictionary.md (v1.1).
-- Run with psql -v ON_ERROR_STOP=1. No warehouse rows are modified.

BEGIN;

DO $guard$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %. Expected shipsense360.', current_database();
    END IF;
END;
$guard$;

CREATE OR REPLACE VIEW mart.vw_logistics_order_base AS
WITH order_population AS (
    SELECT
        f.order_key,
        f.order_id,
        f.order_date_key,
        f.shipping_date_key,
        od.full_date AS order_date,
        sd.full_date AS shipping_date,
        date_trunc('month', od.full_date::timestamp)::date AS order_month_start,
        date_trunc('month', sd.full_date::timestamp)::date AS shipping_month_start,
        od.calendar_year AS order_year,
        od.calendar_quarter AS order_quarter,
        od.calendar_month AS order_month,
        f.shipping_mode_key,
        sm.shipping_mode,
        f.destination_key,
        dest.market,
        dest.order_region,
        dest.order_country,
        dest.order_state,
        dest.order_city,
        f.customer_segment_key,
        cs.customer_segment,
        f.fulfillment_outcome_key,
        fo.delivery_status_source,
        f.order_status_key,
        os.order_status_source,
        f.order_count,
        f.actual_shipping_calendar_days,
        f.scheduled_shipping_days,
        f.shipping_days_difference,
        f.late_delivery_risk_source,
        f.is_shipping_cancelled,
        CASE
            WHEN fo.fulfillment_outcome_key IS NULL
                OR f.fulfillment_outcome_key = 0
                OR fo.delivery_status_source IS NULL
                OR fo.delivery_status_source NOT IN (
                    'Late delivery', 'Advance shipping',
                    'Shipping on time', 'Shipping canceled'
                ) THEN 'UNKNOWN'
            WHEN f.is_shipping_cancelled IS DISTINCT FROM
                    (fo.delivery_status_source = 'Shipping canceled')
                OR f.late_delivery_risk_source IS DISTINCT FROM
                    (CASE WHEN fo.delivery_status_source = 'Late delivery'
                          THEN 1 ELSE 0 END) THEN 'CONFLICT'
            WHEN f.is_shipping_cancelled THEN 'CANCELLED'
            WHEN NOT (
                (fo.delivery_status_source = 'Late delivery' AND f.shipping_days_difference > 0)
                OR (fo.delivery_status_source = 'Advance shipping' AND f.shipping_days_difference < 0)
                OR (fo.delivery_status_source = 'Shipping on time' AND f.shipping_days_difference = 0)
            ) THEN 'CONFLICT'
            ELSE 'ELIGIBLE'
        END AS eligibility_status
    FROM warehouse.fact_order_fulfillment AS f
    LEFT JOIN warehouse.dim_date AS od ON od.date_key = f.order_date_key
    LEFT JOIN warehouse.dim_date AS sd ON sd.date_key = f.shipping_date_key
    LEFT JOIN warehouse.dim_shipping_mode AS sm ON sm.shipping_mode_key = f.shipping_mode_key
    LEFT JOIN warehouse.dim_destination AS dest ON dest.destination_key = f.destination_key
    LEFT JOIN warehouse.dim_customer_segment AS cs ON cs.customer_segment_key = f.customer_segment_key
    LEFT JOIN warehouse.dim_fulfillment_outcome AS fo ON fo.fulfillment_outcome_key = f.fulfillment_outcome_key
    LEFT JOIN warehouse.dim_order_status AS os ON os.order_status_key = f.order_status_key
)
SELECT
    p.*,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' THEN 1 ELSE 0 END AS eligible_order_count,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' AND p.delivery_status_source = 'Late delivery'
         THEN 1 ELSE 0 END AS late_order_count,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' AND p.delivery_status_source = 'Shipping on time'
         THEN 1 ELSE 0 END AS on_schedule_order_count,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' AND p.delivery_status_source = 'Advance shipping'
         THEN 1 ELSE 0 END AS early_order_count,
    CASE WHEN p.is_shipping_cancelled THEN 1 ELSE 0 END AS cancelled_order_count,
    CASE WHEN p.eligibility_status = 'CANCELLED' THEN 1 ELSE 0 END AS consistent_cancelled_order_count,
    CASE WHEN p.eligibility_status = 'UNKNOWN' THEN 1 ELSE 0 END AS unknown_outcome_order_count,
    CASE WHEN p.eligibility_status = 'CONFLICT' THEN 1 ELSE 0 END AS conflicting_outcome_order_count,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' THEN p.actual_shipping_calendar_days END AS eligible_actual_shipping_days,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' THEN p.scheduled_shipping_days END AS eligible_scheduled_shipping_days,
    CASE WHEN p.eligibility_status = 'ELIGIBLE' THEN p.shipping_days_difference END AS eligible_shipping_days_difference
FROM order_population AS p;

COMMENT ON VIEW mart.vw_logistics_order_base IS
    'One row per unique order. Default reporting date: order_date. Includes all orders; eligibility and additive KPI components follow KPI dictionary v1.1.';
COMMENT ON COLUMN mart.vw_logistics_order_base.eligibility_status IS
    'Exclusive classification: UNKNOWN, CONFLICT, CANCELLED or ELIGIBLE, in the contract precedence order.';
COMMENT ON COLUMN mart.vw_logistics_order_base.cancelled_order_count IS
    'Independent source cancellation flag (0/1); can overlap UNKNOWN or CONFLICT in a future snapshot.';
COMMENT ON COLUMN mart.vw_logistics_order_base.consistent_cancelled_order_count IS
    'Exclusive CANCELLED classification (0/1); use this for the population partition.';
COMMENT ON COLUMN mart.vw_logistics_order_base.eligible_actual_shipping_days IS
    'Calendar-day shipping duration for eligible orders only; NULL otherwise. Not confirmed delivery time.';
COMMENT ON COLUMN mart.vw_logistics_order_base.eligible_scheduled_shipping_days IS
    'Scheduled shipping days for eligible orders only; NULL otherwise.';
COMMENT ON COLUMN mart.vw_logistics_order_base.eligible_shipping_days_difference IS
    'Signed actual-minus-scheduled duration for eligible orders only; NULL otherwise.';

COMMIT;
