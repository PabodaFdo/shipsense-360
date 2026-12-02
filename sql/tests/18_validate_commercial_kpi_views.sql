-- ShipSense 360 | Phase 5.4C | Validate nine commercial KPI views
-- Initial Batch 173 snapshot acceptance. Read-only; no test data inserted.
-- Counts/quantities exact; financial comparisons use absolute tolerance 0.0001.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $test$
DECLARE
    g record;
    baseline record;
    r record;
    tol constant double precision := 0.0001;
    key_expr text;
    group_clause text;
    n bigint;
    mismatches bigint;
BEGIN
    IF current_database() <> 'shipsense360' OR current_setting('transaction_read_only') <> 'on' THEN
        RAISE EXCEPTION 'Wrong database or transaction mode';
    END IF;
    SELECT count(*) AS items, sum(quantity) AS qty,
           sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
           sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
    INTO baseline FROM warehouse.fact_order_item;
    IF baseline.items IS DISTINCT FROM 180519::bigint
       OR baseline.qty IS DISTINCT FROM 384079::numeric
       OR NOT COALESCE(abs(baseline.sales - 36784735.013379842::double precision) <= tol
           AND abs(baseline.discount - 3730378.4025925691::double precision) <= tol
           AND abs(baseline.net - 33054402.3802166134::double precision) <= tol
           AND abs(baseline.profit - 3966902.974050357::double precision) <= tol, false) THEN
        RAISE EXCEPTION 'Warehouse snapshot baseline mismatch';
    END IF;
    RAISE NOTICE 'PASS: warehouse snapshot baseline, all six commercial measures';

    -- Each row uses trusted static SQL identifiers, not external inputs.
    FOR g IN SELECT * FROM (VALUES
        ('vw_commercial_kpi_overall', '', 1),
        ('vw_commercial_kpi_monthly', 'order_month_start', 37),
        ('vw_commercial_kpi_product', 'product_key, product_id, product_name, category_id, category_name, department_id, department_name', 118),
        ('vw_commercial_kpi_category', 'category_id, category_name', 51),
        ('vw_commercial_kpi_department', 'department_id, department_name', 11),
        ('vw_commercial_kpi_customer_segment', 'customer_segment_key, customer_segment', 3),
        ('vw_commercial_kpi_market', 'market', 5),
        ('vw_commercial_kpi_region', 'market, order_region', 23),
        ('vw_commercial_kpi_shipping_mode', 'shipping_mode_key, shipping_mode', 4)
    ) AS x(view_name, group_columns, expected_groups)
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_class c JOIN pg_namespace ns ON ns.oid=c.relnamespace
            WHERE ns.nspname='mart' AND c.relname=g.view_name AND c.relkind='v'
        ) THEN RAISE EXCEPTION 'Missing standard view: %', g.view_name; END IF;
        -- JSON arrays encode the entire composite key, including NULL components.
        -- The overall view uses the same empty key on both sides.
        key_expr := 'jsonb_build_array(' || g.group_columns || ')';
        group_clause := CASE WHEN g.group_columns = '' THEN '' ELSE ' GROUP BY ' || g.group_columns END;
        EXECUTE format($sql$
            WITH source_rows AS (
                SELECT i.order_item_id, i.quantity, i.recorded_line_sales,
                i.recorded_discount_amount, i.recorded_net_amount, i.recorded_item_profit,
                i.product_key, p.product_id, p.product_name, p.category_id,
                p.category_name, p.department_id, p.department_name,
                date_trunc('month', od.full_date::timestamp)::date AS order_month_start,
                i.customer_segment_key, cs.customer_segment, d.market, d.order_region,
                i.shipping_mode_key, sm.shipping_mode
                FROM warehouse.fact_order_item i
                LEFT JOIN warehouse.dim_product p ON p.product_key=i.product_key
                LEFT JOIN warehouse.dim_date od ON od.date_key=i.order_date_key
                LEFT JOIN warehouse.dim_customer_segment cs ON cs.customer_segment_key=i.customer_segment_key
                LEFT JOIN warehouse.dim_destination d ON d.destination_key=i.destination_key
                LEFT JOIN warehouse.dim_shipping_mode sm ON sm.shipping_mode_key=i.shipping_mode_key
            ), expected AS (
                SELECT %s AS group_key,
                   COUNT(*) AS total_order_items,
                   SUM(quantity) AS total_quantity,
                   SUM(recorded_line_sales) AS total_recorded_line_sales,
                   SUM(recorded_discount_amount) AS total_recorded_discount_amount,
                   SUM(recorded_net_amount) AS total_recorded_net_amount,
                   SUM(recorded_item_profit) AS total_recorded_item_profit
                FROM source_rows %s
            ), actual AS (
                SELECT %s AS group_key, total_order_items, total_quantity, total_recorded_line_sales, total_recorded_discount_amount, total_recorded_net_amount, total_recorded_item_profit
                FROM mart.%I
            )
            SELECT count(*) FROM expected e FULL JOIN actual a USING (group_key)
            WHERE e.group_key IS NULL OR a.group_key IS NULL
               OR a.total_order_items IS DISTINCT FROM e.total_order_items
               OR a.total_quantity IS DISTINCT FROM e.total_quantity
               OR NOT COALESCE(abs(a.total_recorded_line_sales - e.total_recorded_line_sales) <= $1, false)
               OR NOT COALESCE(abs(a.total_recorded_discount_amount - e.total_recorded_discount_amount) <= $1, false)
               OR NOT COALESCE(abs(a.total_recorded_net_amount - e.total_recorded_net_amount) <= $1, false)
               OR NOT COALESCE(abs(a.total_recorded_item_profit - e.total_recorded_item_profit) <= $1, false)
        $sql$, key_expr, group_clause, key_expr, g.view_name)
        INTO mismatches USING tol;
        IF mismatches <> 0 THEN
            RAISE EXCEPTION '%: % missing, extra or mismatching grouped rows', g.view_name, mismatches;
        END IF;
        EXECUTE format($sql$
            SELECT count(*) AS groups, count(DISTINCT %s) AS unique_groups,
                   sum(total_order_items) AS items, sum(total_quantity) AS qty,
                   sum(total_recorded_line_sales) AS sales,
                   sum(total_recorded_discount_amount) AS discount,
                   sum(total_recorded_net_amount) AS net,
                   sum(total_recorded_item_profit) AS profit
            FROM mart.%I
        $sql$, key_expr, g.view_name) INTO r;
        IF r.groups <> g.expected_groups OR r.groups <> r.unique_groups
           OR r.items IS DISTINCT FROM baseline.items::numeric
           OR r.qty IS DISTINCT FROM baseline.qty
           OR NOT COALESCE(abs(r.sales - baseline.sales) <= tol
               AND abs(r.discount - baseline.discount) <= tol
               AND abs(r.net - baseline.net) <= tol
               AND abs(r.profit - baseline.profit) <= tol, false) THEN
            RAISE EXCEPTION '%: group grain, expected group count or additive rollup mismatch', g.view_name;
        END IF;
        RAISE NOTICE 'PASS: % (% rows); independent warehouse reconciliation and additive rollup', g.view_name, r.groups;
    END LOOP;
    SELECT count(*) INTO n FROM mart.vw_commercial_kpi_category
    WHERE category_name='Electronics' AND category_id IN (13,37);
    IF n <> 2 THEN RAISE EXCEPTION 'Electronics category identity mismatch'; END IF;
    RAISE NOTICE 'PASS: Electronics category IDs 13 and 37 retained as separate groups';
    IF NOT EXISTS (
        SELECT 1 FROM mart.vw_commercial_kpi_monthly
        HAVING count(*)=37 AND min(order_month_start)=DATE '2015-01-01'
            AND max(order_month_start)=DATE '2018-01-01'
            AND count(*) FILTER (WHERE order_month_start IS NULL)=0
    ) THEN RAISE EXCEPTION 'Order-month coverage mismatch'; END IF;
    RAISE NOTICE 'PASS: 37 observed order months, Jan 2015 to Jan 2018, no unknown month';
    RAISE NOTICE 'PHASE 5.4C COMMERCIAL AGGREGATE VIEW VALIDATION: PASS';
END;
$test$;

-- Compact evidence, no individual item records or personal identifiers.
SELECT * FROM mart.vw_commercial_kpi_overall;
SELECT count(*) AS observed_month_groups, min(order_month_start) AS first_order_month,
       max(order_month_start) AS last_order_month,
       count(*) FILTER (WHERE order_month_start IS NULL) AS unknown_month_groups
FROM mart.vw_commercial_kpi_monthly;
SELECT category_id, category_name, total_order_items, total_quantity,
       total_recorded_line_sales, total_recorded_item_profit
FROM mart.vw_commercial_kpi_category
WHERE category_id IN (13,37) ORDER BY category_id;
ROLLBACK;
