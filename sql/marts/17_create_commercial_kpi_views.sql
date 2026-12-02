-- ShipSense 360 | Phase 5.4B | Commercial reporting views
-- KPI dictionary v1.1. All recorded items, including cancelled outcomes.
-- Deploy with psql -v ON_ERROR_STOP=1. Only mart view definitions change.
BEGIN;
DO $guard$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
    IF to_regclass('mart.vw_commercial_item_base') IS NULL THEN
        RAISE EXCEPTION 'Deploy and validate commercial item base first';
    END IF;
END;
$guard$;

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_overall AS
SELECT
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base;
COMMENT ON VIEW mart.vw_commercial_kpi_overall IS
    'Grain: one overall summary row. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_monthly AS
SELECT
    order_month_start,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY order_month_start;
COMMENT ON VIEW mart.vw_commercial_kpi_monthly IS
    'Grain: order_month_start. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_product AS
SELECT
    product_key,
    product_id,
    product_name,
    category_id,
    category_name,
    department_id,
    department_name,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY product_key, product_id, product_name, category_id, category_name, department_id, department_name;
COMMENT ON VIEW mart.vw_commercial_kpi_product IS
    'Grain: product_key, product_id, product_name, category_id, category_name, department_id, department_name. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_category AS
SELECT
    category_id,
    category_name,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY category_id, category_name;
COMMENT ON VIEW mart.vw_commercial_kpi_category IS
    'Grain: category_id, category_name. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_department AS
SELECT
    department_id,
    department_name,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY department_id, department_name;
COMMENT ON VIEW mart.vw_commercial_kpi_department IS
    'Grain: department_id, department_name. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_customer_segment AS
SELECT
    customer_segment_key,
    customer_segment,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY customer_segment_key, customer_segment;
COMMENT ON VIEW mart.vw_commercial_kpi_customer_segment IS
    'Grain: customer_segment_key, customer_segment. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_market AS
SELECT
    market,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY market;
COMMENT ON VIEW mart.vw_commercial_kpi_market IS
    'Grain: market. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_region AS
SELECT
    market,
    order_region,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY market, order_region;
COMMENT ON VIEW mart.vw_commercial_kpi_region IS
    'Grain: market, order_region. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

CREATE OR REPLACE VIEW mart.vw_commercial_kpi_shipping_mode AS
SELECT
    shipping_mode_key,
    shipping_mode,
    COALESCE(SUM(item_count), 0) AS total_order_items,
    SUM(quantity) AS total_quantity,
    SUM(recorded_line_sales) AS total_recorded_line_sales,
    SUM(recorded_discount_amount) AS total_recorded_discount_amount,
    SUM(recorded_net_amount) AS total_recorded_net_amount,
    SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
GROUP BY shipping_mode_key, shipping_mode;
COMMENT ON VIEW mart.vw_commercial_kpi_shipping_mode IS
    'Grain: shipping_mode_key, shipping_mode. All recorded items. Order-date reporting. Financial amounts in unverified source units; no accounting recognition implied.';

COMMIT;
