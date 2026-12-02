-- ShipSense 360 | Phase 5.3B/C | Aggregate logistics view acceptance
-- Read-only. Snapshot-specific independent warehouse comparisons (batch 173).
-- Requires 13_create_logistics_kpi_views.sql. Run with ON_ERROR_STOP=1.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $test$
DECLARE
    g record;
    n bigint;
    group_count bigint;
    select_prefix text;
    group_clause text;
    metric_columns CONSTANT text := 'total_orders, eligible_orders, late_orders, on_schedule_orders, early_orders, cancelled_orders, consistent_cancelled_orders, unknown_outcome_orders, conflicting_outcome_orders, total_actual_shipping_days, total_scheduled_shipping_days, total_shipping_days_difference, late_fulfillment_rate_pct, cancellation_rate_pct, on_schedule_rate_pct, early_fulfillment_rate_pct, avg_actual_shipping_days, avg_scheduled_shipping_days, avg_shipping_days_difference';
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
    -- The independent reference uses the proven snapshot contract: all
    -- non-cancelled orders are eligible. Fail if that premise no longer holds.
    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment f
        LEFT JOIN warehouse.dim_fulfillment_outcome fo USING (fulfillment_outcome_key)
        WHERE f.fulfillment_outcome_key = 0 OR fo.delivery_status_source IS NULL
           OR fo.delivery_status_source NOT IN ('Late delivery','Advance shipping','Shipping on time','Shipping canceled')
           OR f.is_shipping_cancelled IS DISTINCT FROM (fo.delivery_status_source = 'Shipping canceled')
           OR f.late_delivery_risk_source IS DISTINCT FROM (CASE WHEN fo.delivery_status_source = 'Late delivery' THEN 1 ELSE 0 END)
           OR (NOT f.is_shipping_cancelled AND NOT (
               (fo.delivery_status_source = 'Late delivery' AND f.shipping_days_difference > 0)
               OR (fo.delivery_status_source = 'Advance shipping' AND f.shipping_days_difference < 0)
               OR (fo.delivery_status_source = 'Shipping on time' AND f.shipping_days_difference = 0)))
    ) THEN
        RAISE EXCEPTION 'Snapshot reference premise violated; investigate outcome classification';
    END IF;

    -- Exact global components and all seven published ratios/averages.
    IF (SELECT count(*) FROM mart.vw_logistics_kpi_overall) <> 1 OR EXISTS (
        SELECT 1 FROM mart.vw_logistics_kpi_overall
        WHERE ROW(total_orders, eligible_orders, late_orders, on_schedule_orders, early_orders, cancelled_orders, consistent_cancelled_orders, unknown_outcome_orders, conflicting_outcome_orders, total_actual_shipping_days, total_scheduled_shipping_days, total_shipping_days_difference, late_fulfillment_rate_pct, cancellation_rate_pct, on_schedule_rate_pct, early_fulfillment_rate_pct, avg_actual_shipping_days, avg_scheduled_shipping_days, avg_shipping_days_difference)
              IS DISTINCT FROM ROW(65752,62897,36048,11722,15127,2855,2855,0,0,
                  220235,184642,35593,57.3127,4.3421,18.6368,24.0504,
                  3.501518,2.935625,0.565893)
    ) THEN
        RAISE EXCEPTION 'Overall KPI baseline mismatch';
    END IF;
    RAISE NOTICE 'PASS: global snapshot baseline (all 19 measures)';

    -- Fixed, developer-authored grouping list only. No external SQL input.
    FOR g IN SELECT * FROM (VALUES
        ('vw_logistics_kpi_overall', ''),
        ('vw_logistics_kpi_shipping_mode', 'shipping_mode_key, shipping_mode'),
        ('vw_logistics_kpi_monthly', 'order_month_start'),
        ('vw_logistics_kpi_market', 'market'),
        ('vw_logistics_kpi_region', 'market, order_region'),
        ('vw_logistics_kpi_customer_segment', 'customer_segment_key, customer_segment'),
        ('vw_logistics_kpi_region_mode', 'market, order_region, shipping_mode_key, shipping_mode')
    ) AS x(view_name, keys) LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_class c JOIN pg_namespace ns ON ns.oid = c.relnamespace
            WHERE ns.nspname = 'mart' AND c.relname = g.view_name AND c.relkind = 'v'
        ) THEN RAISE EXCEPTION 'Missing standard view: %', g.view_name; END IF;
        select_prefix := CASE WHEN g.keys = '' THEN '' ELSE g.keys || ',' END;
        group_clause := CASE WHEN g.keys = '' THEN '' ELSE 'GROUP BY ' || g.keys END;
        -- EXCEPT ALL is bidirectional: detects missing, extra, duplicate and
        -- mismatching rows, including NULL keys and NULL measures.
        EXECUTE format($query$
WITH reference_orders AS (
    SELECT f.is_shipping_cancelled, f.actual_shipping_calendar_days,
           f.scheduled_shipping_days, f.shipping_days_difference,
           fo.delivery_status_source,
           f.shipping_mode_key, sm.shipping_mode,
           od.full_date - (od.day_of_month::integer - 1) AS order_month_start,
           d.market, d.order_region,
           f.customer_segment_key, cs.customer_segment
    FROM warehouse.fact_order_fulfillment f
    LEFT JOIN warehouse.dim_fulfillment_outcome fo USING (fulfillment_outcome_key)
    LEFT JOIN warehouse.dim_shipping_mode sm USING (shipping_mode_key)
    LEFT JOIN warehouse.dim_date od ON od.date_key = f.order_date_key
    LEFT JOIN warehouse.dim_destination d USING (destination_key)
    LEFT JOIN warehouse.dim_customer_segment cs USING (customer_segment_key)
), components AS (
    SELECT %s
        count(*) AS total_orders,
        count(*) FILTER (WHERE NOT is_shipping_cancelled) AS eligible_orders,
        count(*) FILTER (WHERE NOT is_shipping_cancelled AND delivery_status_source = 'Late delivery') AS late_orders,
        count(*) FILTER (WHERE NOT is_shipping_cancelled AND delivery_status_source = 'Shipping on time') AS on_schedule_orders,
        count(*) FILTER (WHERE NOT is_shipping_cancelled AND delivery_status_source = 'Advance shipping') AS early_orders,
        count(*) FILTER (WHERE is_shipping_cancelled) AS cancelled_orders,
        count(*) FILTER (WHERE is_shipping_cancelled) AS consistent_cancelled_orders,
        0::bigint AS unknown_outcome_orders,
        0::bigint AS conflicting_outcome_orders,
        SUM(actual_shipping_calendar_days) FILTER (WHERE NOT is_shipping_cancelled) AS total_actual_shipping_days,
        SUM(scheduled_shipping_days) FILTER (WHERE NOT is_shipping_cancelled) AS total_scheduled_shipping_days,
        SUM(shipping_days_difference) FILTER (WHERE NOT is_shipping_cancelled) AS total_shipping_days_difference
    FROM reference_orders
    %s
), expected AS (
    SELECT components.*,
        round(100.0 * late_orders / NULLIF(eligible_orders, 0), 4) AS late_fulfillment_rate_pct,
        round(100.0 * cancelled_orders / NULLIF(total_orders, 0), 4) AS cancellation_rate_pct,
        round(100.0 * on_schedule_orders / NULLIF(eligible_orders, 0), 4) AS on_schedule_rate_pct,
        round(100.0 * early_orders / NULLIF(eligible_orders, 0), 4) AS early_fulfillment_rate_pct,
        round(total_actual_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_actual_shipping_days,
        round(total_scheduled_shipping_days / NULLIF(eligible_orders, 0), 6) AS avg_scheduled_shipping_days,
        round(total_shipping_days_difference / NULLIF(eligible_orders, 0), 6) AS avg_shipping_days_difference
    FROM components
), observed AS (
    SELECT %s FROM mart.%I
), differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM observed)
    UNION ALL
    (SELECT * FROM observed EXCEPT ALL SELECT * FROM expected)
)
SELECT count(*) FROM differences
        $query$, select_prefix, group_clause, select_prefix || metric_columns, g.view_name)
        INTO n;
        IF n <> 0 THEN RAISE EXCEPTION '%: % unmatched rows against direct warehouse reference', g.view_name,n; END IF;

        -- Every disjoint grouping must roll up to the same global components.
        -- Rates and averages are deliberately not summed or averaged here.
        EXECUTE format($roll$
            SELECT count(*) FROM (
                SELECT COALESCE(SUM(total_orders),0), COALESCE(SUM(eligible_orders),0), COALESCE(SUM(late_orders),0), COALESCE(SUM(on_schedule_orders),0), COALESCE(SUM(early_orders),0), COALESCE(SUM(cancelled_orders),0), COALESCE(SUM(consistent_cancelled_orders),0), COALESCE(SUM(unknown_outcome_orders),0), COALESCE(SUM(conflicting_outcome_orders),0), SUM(total_actual_shipping_days), SUM(total_scheduled_shipping_days), SUM(total_shipping_days_difference) FROM mart.%I
                EXCEPT ALL
                SELECT total_orders, eligible_orders, late_orders, on_schedule_orders, early_orders, cancelled_orders, consistent_cancelled_orders, unknown_outcome_orders, conflicting_outcome_orders, total_actual_shipping_days, total_scheduled_shipping_days, total_shipping_days_difference FROM mart.vw_logistics_kpi_overall
            ) d
        $roll$, g.view_name) INTO n;
        IF n <> 0 THEN RAISE EXCEPTION '%: component rollup mismatch',g.view_name; END IF;
        EXECUTE format('SELECT count(*) FROM mart.%I',g.view_name) INTO group_count;
        RAISE NOTICE 'PASS: % (% rows); exact warehouse reconciliation and additive rollup',g.view_name,group_count;
    END LOOP;
    -- Independent historical shipping-mode checkpoint from Step 5.2C.
    IF EXISTS (
        WITH expected(shipping_mode,total_orders,eligible_orders,late_orders,late_fulfillment_rate_pct) AS (
            VALUES ('First Class',10079,9602,9602,100.0000),
                   ('Same Day',3571,3407,1648,48.3710),
                   ('Second Class',12778,12256,9803,79.9853),
                   ('Standard Class',39324,37632,14995,39.8464)
        ), observed AS (
            SELECT shipping_mode,total_orders,eligible_orders,late_orders,late_fulfillment_rate_pct
            FROM mart.vw_logistics_kpi_shipping_mode
        )
        (SELECT * FROM expected EXCEPT ALL SELECT * FROM observed)
        UNION ALL
        (SELECT * FROM observed EXCEPT ALL SELECT * FROM expected)
    ) THEN RAISE EXCEPTION 'Historical shipping-mode baseline mismatch'; END IF;
    RAISE NOTICE 'PASS: four historical shipping-mode baselines';
    RAISE NOTICE 'PHASE 5.3B AGGREGATE LOGISTICS VIEW VALIDATION: PASS';
END;
$test$;

-- Compact evidence: full overall record, observed group counts and month range.
SELECT * FROM mart.vw_logistics_kpi_overall;
SELECT count(*) AS observed_month_groups, min(order_month_start) AS first_order_month,
       max(order_month_start) AS last_order_month,
       count(*) FILTER (WHERE order_month_start IS NULL) AS unknown_month_groups
FROM mart.vw_logistics_kpi_monthly;
SELECT shipping_mode, total_orders, eligible_orders, late_orders, late_fulfillment_rate_pct
FROM mart.vw_logistics_kpi_shipping_mode ORDER BY shipping_mode;
ROLLBACK;
