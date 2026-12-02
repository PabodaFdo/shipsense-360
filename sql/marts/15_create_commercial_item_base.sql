-- ShipSense 360 | Phase 5.4A | Commercial item-grain base view
-- Target: shipsense360. KPI contract: business_kpi_dictionary.md v1.1.
-- Deploy with psql -v ON_ERROR_STOP=1. No warehouse data is modified.

BEGIN;

DO $guard$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %. Expected shipsense360.', current_database();
    END IF;
END;
$guard$;

CREATE OR REPLACE VIEW mart.vw_commercial_item_base AS
SELECT
    i.order_item_key,
    i.order_item_id,
    i.order_id,
    i.product_key,
    p.product_id,
    p.product_name,
    p.category_id,
    p.category_name,
    p.department_id,
    p.department_name,
    i.order_date_key,
    i.shipping_date_key,
    od.full_date AS order_date,
    sd.full_date AS shipping_date,
    date_trunc('month', od.full_date::timestamp)::date AS order_month_start,
    date_trunc('month', sd.full_date::timestamp)::date AS shipping_month_start,
    od.calendar_year AS order_year,
    od.calendar_quarter AS order_quarter,
    od.calendar_month AS order_month,
    i.shipping_mode_key,
    sm.shipping_mode,
    i.destination_key,
    dest.market,
    dest.order_region,
    dest.order_country,
    dest.order_state,
    dest.order_city,
    i.customer_segment_key,
    cs.customer_segment,
    i.fulfillment_outcome_key,
    fo.delivery_status_source,
    i.order_status_key,
    os.order_status_source,
    1::smallint AS item_count,
    i.quantity,
    i.recorded_unit_price,
    i.recorded_line_sales,
    i.recorded_discount_amount,
    i.recorded_net_amount,
    i.recorded_item_profit,
    i.reported_discount_rate,
    i.reported_profit_ratio
FROM warehouse.fact_order_item AS i
LEFT JOIN warehouse.dim_product AS p ON p.product_key = i.product_key
LEFT JOIN warehouse.dim_date AS od ON od.date_key = i.order_date_key
LEFT JOIN warehouse.dim_date AS sd ON sd.date_key = i.shipping_date_key
LEFT JOIN warehouse.dim_shipping_mode AS sm ON sm.shipping_mode_key = i.shipping_mode_key
LEFT JOIN warehouse.dim_destination AS dest ON dest.destination_key = i.destination_key
LEFT JOIN warehouse.dim_customer_segment AS cs ON cs.customer_segment_key = i.customer_segment_key
LEFT JOIN warehouse.dim_fulfillment_outcome AS fo ON fo.fulfillment_outcome_key = i.fulfillment_outcome_key
LEFT JOIN warehouse.dim_order_status AS os ON os.order_status_key = i.order_status_key;

COMMENT ON VIEW mart.vw_commercial_item_base IS
    'One row per unique order item. All recorded items included, including cancelled outcomes. Default reporting date: order_date. KPI contract v1.1.';
COMMENT ON COLUMN mart.vw_commercial_item_base.order_id IS
    'Parent business order ID. Repeats across items; distinct order counts are not additive across product groups.';
COMMENT ON COLUMN mart.vw_commercial_item_base.item_count IS
    'Additive item-grain count component, one per item.';
COMMENT ON COLUMN mart.vw_commercial_item_base.category_id IS
    'Source category identifier; group with category_name, not by name alone.';
COMMENT ON COLUMN mart.vw_commercial_item_base.recorded_line_sales IS
    'Original recorded line amount; sum once per item. Do not multiply by quantity. Currency and accounting recognition are unverified.';
COMMENT ON COLUMN mart.vw_commercial_item_base.recorded_item_profit IS
    'Original recorded item profit amount; negative values retained. Not independently verified accounting profit.';
COMMENT ON COLUMN mart.vw_commercial_item_base.recorded_unit_price IS
    'Non-additive source unit price; not a total sales measure.';
COMMENT ON COLUMN mart.vw_commercial_item_base.reported_discount_rate IS
    'Non-additive source rate; do not reconstruct recorded discount amounts from it.';
COMMENT ON COLUMN mart.vw_commercial_item_base.reported_profit_ratio IS
    'Non-additive source ratio; original calculation unverified. Not an aggregate profit margin.';

COMMIT;
