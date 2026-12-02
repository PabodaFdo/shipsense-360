-- ShipSense 360 | Phase 5.4A | Direct commercial base-view validation
-- Original Batch 173 snapshot; absolute financial tolerance: 0.0001.
-- Execute with psql -v ON_ERROR_STOP=1. Read-only; raises on failure.

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

DO $test$
DECLARE
    actual RECORD;
    expected RECORD;
    g RECORD;
    n BIGINT;
    tol CONSTANT DOUBLE PRECISION := 0.0001;
BEGIN
    IF current_database() <> 'shipsense360'
        OR current_setting('transaction_read_only') <> 'on' THEN
        RAISE EXCEPTION 'Incorrect database or transaction mode';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_class c JOIN pg_namespace s ON s.oid = c.relnamespace
        WHERE s.nspname = 'mart' AND c.relname = 'vw_commercial_item_base' AND c.relkind = 'v'
    ) OR EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'mart' AND table_name = 'vw_commercial_item_base'
          AND column_name IN ('customer_id', 'order_count', 'order_key',
              'late_order_count', 'eligible_order_count', 'cancelled_order_count',
              'actual_shipping_calendar_days', 'scheduled_shipping_days', 'shipping_days_difference')
    ) THEN
        RAISE EXCEPTION 'View type or excluded identifiers/measures mismatch';
    END IF;
    RAISE NOTICE 'PASS: standard view and excluded customer/order-grain measures';

    SELECT count(*) AS rows, count(DISTINCT order_item_id) AS ids,
           count(DISTINCT order_item_key) AS keys, count(DISTINCT order_id) AS orders,
           sum(item_count) AS items
    INTO actual FROM mart.vw_commercial_item_base;
    IF ROW(actual.rows, actual.ids, actual.keys, actual.orders, actual.items)
        IS DISTINCT FROM ROW(180519::bigint, 180519::bigint, 180519::bigint, 65752::bigint, 180519::bigint)
        OR EXISTS (
            SELECT 1 FROM warehouse.fact_order_item i
            FULL JOIN mart.vw_commercial_item_base v USING (order_item_id)
            WHERE i.order_item_id IS NULL OR v.order_item_id IS NULL
        ) THEN
        RAISE EXCEPTION 'Item grain or exact business-key coverage mismatch';
    END IF;
    RAISE NOTICE 'PASS: 180519 rows, unique item IDs and keys, exact item coverage; 65752 distinct parent orders';

    -- Exact row-level fact and dimension projection. No tolerance is needed
    -- for stored values copied without transformation or aggregation.
    SELECT count(*) INTO n
    FROM warehouse.fact_order_item i
    JOIN mart.vw_commercial_item_base v USING (order_item_id)
    LEFT JOIN warehouse.dim_product p ON p.product_key = i.product_key
    LEFT JOIN warehouse.dim_date od ON od.date_key = i.order_date_key
    LEFT JOIN warehouse.dim_date sd ON sd.date_key = i.shipping_date_key
    LEFT JOIN warehouse.dim_shipping_mode sm ON sm.shipping_mode_key = i.shipping_mode_key
    LEFT JOIN warehouse.dim_destination d ON d.destination_key = i.destination_key
    LEFT JOIN warehouse.dim_customer_segment cs ON cs.customer_segment_key = i.customer_segment_key
    LEFT JOIN warehouse.dim_fulfillment_outcome fo ON fo.fulfillment_outcome_key = i.fulfillment_outcome_key
    LEFT JOIN warehouse.dim_order_status os ON os.order_status_key = i.order_status_key
    WHERE ROW(v.order_item_key, v.order_id, v.product_key, v.order_date_key,
              v.shipping_date_key, v.shipping_mode_key, v.destination_key,
              v.customer_segment_key, v.fulfillment_outcome_key, v.order_status_key,
              v.quantity, v.recorded_unit_price, v.recorded_line_sales,
              v.recorded_discount_amount, v.recorded_net_amount, v.recorded_item_profit,
              v.reported_discount_rate, v.reported_profit_ratio, v.item_count)
          IS DISTINCT FROM
          ROW(i.order_item_key, i.order_id, i.product_key, i.order_date_key,
              i.shipping_date_key, i.shipping_mode_key, i.destination_key,
              i.customer_segment_key, i.fulfillment_outcome_key, i.order_status_key,
              i.quantity, i.recorded_unit_price, i.recorded_line_sales,
              i.recorded_discount_amount, i.recorded_net_amount, i.recorded_item_profit,
              i.reported_discount_rate, i.reported_profit_ratio, 1::smallint)
       OR ROW(v.product_id, v.product_name, v.category_id, v.category_name,
              v.department_id, v.department_name, v.order_date, v.shipping_date,
              v.order_month_start, v.shipping_month_start, v.order_year, v.order_quarter,
              v.order_month, v.shipping_mode, v.market, v.order_region, v.order_country,
              v.order_state, v.order_city, v.customer_segment, v.delivery_status_source,
              v.order_status_source)
          IS DISTINCT FROM
          ROW(p.product_id, p.product_name, p.category_id, p.category_name,
              p.department_id, p.department_name, od.full_date, sd.full_date,
              date_trunc('month', od.full_date::timestamp)::date,
              date_trunc('month', sd.full_date::timestamp)::date,
              od.calendar_year, od.calendar_quarter, od.calendar_month,
              sm.shipping_mode, d.market, d.order_region, d.order_country,
              d.order_state, d.order_city, cs.customer_segment, fo.delivery_status_source,
              os.order_status_source);
    IF n <> 0 THEN RAISE EXCEPTION 'Row projection mismatch: % items', n; END IF;
    RAISE NOTICE 'PASS: exact fact and dimension projection for all 180519 items';

    SELECT count(*) AS items, sum(quantity) AS qty,
           sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
           sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
    INTO actual FROM mart.vw_commercial_item_base;
    SELECT count(*) AS items, sum(quantity) AS qty,
           sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
           sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
    INTO expected FROM warehouse.fact_order_item;
    IF ROW(actual.items, actual.qty) IS DISTINCT FROM ROW(180519::bigint, 384079::numeric)
       OR ROW(actual.items, actual.qty) IS DISTINCT FROM ROW(expected.items, expected.qty)
       OR NOT COALESCE(abs(actual.sales - expected.sales) <= tol
           AND abs(actual.discount - expected.discount) <= tol
           AND abs(actual.net - expected.net) <= tol
           AND abs(actual.profit - expected.profit) <= tol
           AND abs(actual.sales - 36784735.013379842::double precision) <= tol
           AND abs(actual.discount - 3730378.4025925691::double precision) <= tol
           AND abs(actual.net - 33054402.3802166134::double precision) <= tol
           AND abs(actual.profit - 3966902.974050357::double precision) <= tol, false) THEN
        RAISE EXCEPTION 'Global commercial baseline mismatch';
    END IF;
    RAISE NOTICE 'PASS: all six commercial KPI baselines and source financial tolerance';

    -- Independently compare filtered mode and category populations. Exact counts
    -- and quantities; floating aggregates use the existing absolute tolerance.
    FOR g IN
        SELECT 'shipping_mode'::text AS domain, shipping_mode_key::bigint AS group_key
        FROM warehouse.fact_order_item GROUP BY shipping_mode_key
        UNION ALL
        SELECT 'category', p.category_id
        FROM warehouse.fact_order_item i JOIN warehouse.dim_product p USING (product_key)
        GROUP BY p.category_id
    LOOP
        SELECT count(*) AS items, sum(quantity) AS qty,
               sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
               sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
        INTO actual FROM mart.vw_commercial_item_base v
        WHERE (g.domain = 'shipping_mode' AND v.shipping_mode_key = g.group_key)
           OR (g.domain = 'category' AND v.category_id IS NOT DISTINCT FROM g.group_key);
        SELECT count(*) AS items, sum(i.quantity) AS qty,
               sum(i.recorded_line_sales) AS sales, sum(i.recorded_discount_amount) AS discount,
               sum(i.recorded_net_amount) AS net, sum(i.recorded_item_profit) AS profit
        INTO expected FROM warehouse.fact_order_item i
        JOIN warehouse.dim_product p USING (product_key)
        WHERE (g.domain = 'shipping_mode' AND i.shipping_mode_key = g.group_key)
           OR (g.domain = 'category' AND p.category_id IS NOT DISTINCT FROM g.group_key);
        IF ROW(actual.items, actual.qty) IS DISTINCT FROM ROW(expected.items, expected.qty)
           OR NOT COALESCE(abs(actual.sales - expected.sales) <= tol
               AND abs(actual.discount - expected.discount) <= tol
               AND abs(actual.net - expected.net) <= tol
               AND abs(actual.profit - expected.profit) <= tol, false) THEN
            RAISE EXCEPTION 'Filtered KPI mismatch: % key %', g.domain, g.group_key;
        END IF;
    END LOOP;
    RAISE NOTICE 'PASS: all observed shipping-mode and category filters';

    SELECT count(DISTINCT category_id) INTO n FROM mart.vw_commercial_item_base
    WHERE category_name = 'Electronics' AND category_id IN (13, 37);
    IF n <> 2 THEN RAISE EXCEPTION 'Electronics category IDs 13 and 37 not both represented'; END IF;
    RAISE NOTICE 'PASS: distinct Electronics category IDs 13 and 37 retained';

    SELECT count(*) AS cancelled_items, count(DISTINCT order_id) AS cancelled_orders
    INTO actual FROM mart.vw_commercial_item_base WHERE delivery_status_source = 'Shipping canceled';
    SELECT count(*) AS cancelled_items, count(DISTINCT i.order_id) AS cancelled_orders
    INTO expected FROM warehouse.fact_order_item i
    JOIN warehouse.fact_order_fulfillment f USING (order_id) WHERE f.is_shipping_cancelled;
    IF ROW(actual.cancelled_items, actual.cancelled_orders)
        IS DISTINCT FROM ROW(expected.cancelled_items, expected.cancelled_orders)
        OR actual.cancelled_orders <> 2855 THEN
        RAISE EXCEPTION 'Cancelled item coverage mismatch';
    END IF;
    SELECT count(*) INTO n FROM mart.vw_commercial_item_base WHERE recorded_item_profit < 0;
    IF n <> 33784 OR n <> (SELECT count(*) FROM warehouse.fact_order_item WHERE recorded_item_profit < 0) THEN
        RAISE EXCEPTION 'Negative item profit retention mismatch: %', n;
    END IF;
    RAISE NOTICE 'PASS: cancelled items and negative recorded profit retained (% cancelled items, % negative-profit items)', actual.cancelled_items, n;

    SELECT count(*) AS items, sum(quantity) AS qty,
           sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
           sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
    INTO actual FROM mart.vw_commercial_item_base WHERE false;
    IF actual.items <> 0 OR actual.qty IS NOT NULL OR actual.sales IS NOT NULL
        OR actual.discount IS NOT NULL OR actual.net IS NOT NULL OR actual.profit IS NOT NULL THEN
        RAISE EXCEPTION 'Empty commercial population mismatch';
    END IF;
    RAISE NOTICE 'PASS: empty population returns zero count and NULL quantity/financial sums';
    RAISE NOTICE 'PHASE 5.4A COMMERCIAL BASE VIEW VALIDATION: PASS';
END;
$test$;

SELECT count(*) AS view_rows, count(DISTINCT order_item_id) AS unique_order_items,
       count(DISTINCT order_id) AS distinct_parent_orders,
       sum(item_count) AS total_order_items, sum(quantity) AS total_quantity,
       sum(recorded_line_sales) AS total_recorded_line_sales,
       sum(recorded_discount_amount) AS total_recorded_discount_amount,
       sum(recorded_net_amount) AS total_recorded_net_amount,
       sum(recorded_item_profit) AS total_recorded_item_profit,
       count(*) FILTER (WHERE delivery_status_source = 'Shipping canceled') AS cancelled_items,
       count(*) FILTER (WHERE recorded_item_profit < 0) AS negative_profit_items,
       count(DISTINCT product_id) AS observed_products,
       count(DISTINCT category_id) AS observed_categories,
       count(DISTINCT department_id) AS observed_departments
FROM mart.vw_commercial_item_base;

ROLLBACK;
