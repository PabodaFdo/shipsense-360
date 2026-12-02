-- ShipSense 360 | Phase 5.7 | Integrated mart acceptance, initial Batch 173
-- Evidence: Phase 4 warehouse_reconciliation.csv, KPI dictionary v1.1,
-- scripts 10, 12, 14, 16, 18 and shared-grain checks in script 19.
-- Read-only; no synthetic inserts, DDL, ETL reload or global tuning.
-- Revision 2: separate assertion blocks and set-based relationship checks
-- after the initial wide-view relationship check reached statement_timeout.
-- All blocks still share one read-only repeatable-read transaction.
-- Run with psql -X -v ON_ERROR_STOP=1. Any failed assertion aborts.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '120s';
SET LOCAL lock_timeout = '5s';

\echo VALIDATION: snapshot_metadata
DO $test$
DECLARE
    r record;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
    IF NOT EXISTS (SELECT 1 FROM audit.etl_batch
                   WHERE batch_id=173 AND status='SUCCEEDED'
                     AND source_row_count=180519 AND staged_row_count=180519)
       OR (SELECT count(*) FROM staging.dataco_raw) <> 180519 THEN
        RAISE EXCEPTION 'Batch 173 audit/staging baseline mismatch';
    END IF;
    SELECT count(*) AS total,
           count(*) FILTER (WHERE viewname LIKE 'vw_logistics_%') AS logistics,
           count(*) FILTER (WHERE viewname LIKE 'vw_commercial_%') AS commercial
    INTO r FROM pg_views WHERE schemaname='mart';
    IF ROW(r.total,r.logistics,r.commercial) IS DISTINCT FROM ROW(18,8,10) THEN
        RAISE EXCEPTION 'Mart inventory mismatch: %', r;
    END IF;
    RAISE NOTICE 'PASS: Batch 173 audit/staging counts and 18 standard mart views';

END;
$test$;

\echo VALIDATION: grain
DO $test$
DECLARE
    r record;
BEGIN
    -- Grain and exact business-key coverage across BOTH fact/base pairs.
    SELECT count(*) AS n, count(DISTINCT order_id) AS ids,
           count(DISTINCT order_key) AS keys
    INTO r FROM mart.vw_logistics_order_base;
    IF ROW(r.n,r.ids,r.keys) IS DISTINCT FROM ROW(65752,65752,65752)
       OR EXISTS (SELECT 1 FROM warehouse.fact_order_fulfillment f
                  FULL JOIN mart.vw_logistics_order_base l USING (order_id)
                  WHERE f.order_id IS NULL OR l.order_id IS NULL
                     OR f.order_key IS DISTINCT FROM l.order_key) THEN
        RAISE EXCEPTION 'Order grain or source coverage mismatch';
    END IF;
    SELECT count(*) AS n, count(DISTINCT order_item_id) AS ids,
           count(DISTINCT order_item_key) AS keys, count(DISTINCT order_id) AS parents
    INTO r FROM mart.vw_commercial_item_base;
    IF ROW(r.n,r.ids,r.keys,r.parents) IS DISTINCT FROM ROW(180519,180519,180519,65752)
       OR EXISTS (SELECT 1 FROM warehouse.fact_order_item f
                  FULL JOIN mart.vw_commercial_item_base c USING (order_item_id)
                  WHERE f.order_item_id IS NULL OR c.order_item_id IS NULL
                     OR ROW(f.order_item_key,f.order_id) IS DISTINCT FROM ROW(c.order_item_key,c.order_id)) THEN
        RAISE EXCEPTION 'Item grain or source coverage mismatch';
    END IF;
    RAISE NOTICE 'PASS: both base grains and exact business-key coverage';

END;
$test$;

\echo VALIDATION: relationships
DO $test$
DECLARE
    r record;
BEGIN
    -- Full joins require a set-based hash/merge join rather than a per-row
    -- correlated lookup. Materialize each projection once before joining.
    -- A FULL JOIN also detects parents with no items in this snapshot.
    WITH c AS MATERIALIZED (
        SELECT order_id,order_date_key,shipping_date_key,shipping_mode_key,
               destination_key,customer_segment_key,fulfillment_outcome_key,order_status_key,
               order_date,shipping_date,order_month_start,shipping_month_start,
               shipping_mode,market,order_region,order_country,order_state,order_city,
               customer_segment,delivery_status_source,order_status_source
        FROM mart.vw_commercial_item_base
    ), l AS MATERIALIZED (
        SELECT order_id,order_date_key,shipping_date_key,shipping_mode_key,
               destination_key,customer_segment_key,fulfillment_outcome_key,order_status_key,
               order_date,shipping_date,order_month_start,shipping_month_start,
               shipping_mode,market,order_region,order_country,order_state,order_city,
               customer_segment,delivery_status_source,order_status_source
        FROM mart.vw_logistics_order_base
    )
    SELECT count(*) AS joined_rows,
           count(*) FILTER (WHERE l.order_id IS NULL) AS orphan_items,
           count(*) FILTER (WHERE c.order_id IS NULL) AS parents_without_items,
           count(*) FILTER (WHERE c.order_id IS NOT NULL AND l.order_id IS NOT NULL AND
            ROW(c.order_date_key,c.shipping_date_key,c.shipping_mode_key,
                c.destination_key,c.customer_segment_key,c.fulfillment_outcome_key,c.order_status_key,
                c.order_date,c.shipping_date,c.order_month_start,c.shipping_month_start,
                c.shipping_mode,c.market,c.order_region,c.order_country,c.order_state,c.order_city,
                c.customer_segment,c.delivery_status_source,c.order_status_source)
            IS DISTINCT FROM
            ROW(l.order_date_key,l.shipping_date_key,l.shipping_mode_key,
                l.destination_key,l.customer_segment_key,l.fulfillment_outcome_key,l.order_status_key,
                l.order_date,l.shipping_date,l.order_month_start,l.shipping_month_start,
                l.shipping_mode,l.market,l.order_region,l.order_country,l.order_state,l.order_city,
                l.customer_segment,l.delivery_status_source,l.order_status_source)) AS mismatches
    INTO r FROM c FULL JOIN l USING (order_id);
    IF ROW(r.joined_rows,r.orphan_items,r.parents_without_items,r.mismatches)
       IS DISTINCT FROM ROW(180519,0,0,0) THEN
        RAISE EXCEPTION 'Mart parent coverage or shared reporting attributes mismatch: %',r;
    END IF;
    RAISE NOTICE 'PASS: mart parent coverage and shared reporting attributes; joined rows=%; mismatches=%',r.joined_rows,r.mismatches;

    SELECT count(*) AS joined_rows,
           count(*) FILTER (WHERE f.order_id IS NULL) AS orphan_items,
           count(*) FILTER (WHERE i.order_id IS NULL) AS parents_without_items,
           count(*) FILTER (WHERE i.order_id IS NOT NULL AND f.order_id IS NOT NULL AND
            ROW(i.order_date_key,i.shipping_date_key,i.shipping_mode_key,i.destination_key,
                i.customer_segment_key,i.fulfillment_outcome_key,i.order_status_key)
            IS DISTINCT FROM
            ROW(f.order_date_key,f.shipping_date_key,f.shipping_mode_key,f.destination_key,
                f.customer_segment_key,f.fulfillment_outcome_key,f.order_status_key)) AS mismatches
    INTO r FROM warehouse.fact_order_item i
    FULL JOIN warehouse.fact_order_fulfillment f USING (order_id);
    IF ROW(r.joined_rows,r.orphan_items,r.parents_without_items,r.mismatches)
       IS DISTINCT FROM ROW(180519,0,0,0) THEN
        RAISE EXCEPTION 'Warehouse parent coverage or shared dimension keys mismatch: %',r;
    END IF;
    RAISE NOTICE 'PASS: all item parents and seven shared dimension roles agree; warehouse mismatches=%',r.mismatches;

END;
$test$;

\echo VALIDATION: unknown_members
DO $test$
DECLARE
    g record;
    n bigint;
    r record;
BEGIN
    -- Unknown members exist but the original snapshot uses none of them.
    FOR g IN SELECT * FROM (VALUES
        ('dim_date','date_key'),('dim_shipping_mode','shipping_mode_key'),
        ('dim_destination','destination_key'),('dim_customer_segment','customer_segment_key'),
        ('dim_product','product_key'),('dim_fulfillment_outcome','fulfillment_outcome_key'),
        ('dim_order_status','order_status_key')
    ) AS x(table_name,key_name) LOOP
        EXECUTE format('SELECT count(*) FROM warehouse.%I WHERE %I=0',g.table_name,g.key_name) INTO n;
        IF n<>1 THEN RAISE EXCEPTION 'Reserved member missing or duplicated: %',g.table_name; END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM mart.vw_logistics_order_base WHERE
          0 IN (order_date_key,shipping_date_key,shipping_mode_key,destination_key,
                customer_segment_key,fulfillment_outcome_key,order_status_key)
          OR order_date IS NULL OR shipping_date IS NULL OR shipping_mode IS NULL
          OR market IS NULL OR order_region IS NULL OR customer_segment IS NULL
          OR delivery_status_source IS NULL OR order_status_source IS NULL)
       OR EXISTS (SELECT 1 FROM mart.vw_commercial_item_base WHERE
          0 IN (order_date_key,shipping_date_key,shipping_mode_key,destination_key,
                customer_segment_key,fulfillment_outcome_key,order_status_key,product_key)
          OR product_id IS NULL OR category_id IS NULL OR department_id IS NULL) THEN
        RAISE EXCEPTION 'Unexpected unknown or unresolved member in original snapshot';
    END IF;
    -- Read-only fixture: reserved key 0 resolves; an absent key is preserved
    -- by LEFT JOIN. This is a join-pattern test, not a mutated deployed-view test.
    WITH fixture(k) AS (VALUES (0), (-1), (NULL::integer))
    SELECT count(*) AS n, count(d.fulfillment_outcome_key) AS resolved,
           count(*) FILTER (WHERE d.fulfillment_outcome_key=0) AS reserved,
           count(*) FILTER (WHERE d.fulfillment_outcome_key IS NULL) AS missing
    INTO r FROM fixture f LEFT JOIN warehouse.dim_fulfillment_outcome d ON f.k=d.fulfillment_outcome_key;
    IF ROW(r.n,r.resolved,r.reserved,r.missing) IS DISTINCT FROM ROW(3,1,1,2) THEN
        RAISE EXCEPTION 'Unknown/missing lookup fixture failed';
    END IF;
    RAISE NOTICE 'PASS: seven reserved members, no unexpected unknown references, LEFT JOIN fixture';

END;
$test$;

\echo VALIDATION: eligibility
DO $test$
BEGIN
    -- Independent snapshot eligibility guard. Previous script 10 tests synthetic
    -- UNKNOWN/CONFLICT precedence. This reference intentionally uses known,
    -- consistent source labels and flags, and aborts if that assumption changes.
    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment f
        LEFT JOIN warehouse.dim_fulfillment_outcome o USING (fulfillment_outcome_key)
        WHERE o.fulfillment_outcome_key IS NULL OR f.fulfillment_outcome_key=0
           OR o.delivery_status_source IS NULL OR o.delivery_status_source NOT IN
                ('Late delivery','Advance shipping','Shipping on time','Shipping canceled')
           OR f.is_shipping_cancelled IS DISTINCT FROM (o.delivery_status_source='Shipping canceled')
           OR f.late_delivery_risk_source IS DISTINCT FROM (o.delivery_status_source='Late delivery')::integer
           OR (NOT f.is_shipping_cancelled AND NOT (
                (o.delivery_status_source='Late delivery' AND f.shipping_days_difference>0)
             OR (o.delivery_status_source='Advance shipping' AND f.shipping_days_difference<0)
             OR (o.delivery_status_source='Shipping on time' AND f.shipping_days_difference=0)))
    ) THEN RAISE EXCEPTION 'Snapshot eligibility assumption failed; investigate before using reference'; END IF;
    RAISE NOTICE 'PASS: independent source outcome/flag/duration consistency guard';

END;
$test$;

\echo VALIDATION: filters
DO $test$
DECLARE
    g record;
    a record;
    e record;
    tol CONSTANT double precision := 0.0001;
BEGIN
    -- Equivalent shared filters applied separately to the mart and the facts.
    -- Commercial items selected by parent membership, justified by the key checks above.
    -- Date role is explicit: never filter order and shipping dates simultaneously by default.
    FOR g IN SELECT * FROM (VALUES
        ('all_history','order',NULL::date,NULL::date,NULL::text,NULL::text,false,false,false),
        ('order_month_sep_2017','order',DATE '2017-09-01',DATE '2017-10-01',NULL,NULL,false,false,false),
        ('shipping_month_feb_2018','shipping',DATE '2018-02-01',DATE '2018-03-01',NULL,NULL,false,false,false),
        ('europe_standard_2017','order',DATE '2017-01-01',DATE '2018-01-01','Europe','Standard Class',false,false,false),
        ('cancelled_only','order',NULL,NULL,NULL,NULL,true,false,false),
        ('unknown_outcome_only','order',NULL,NULL,NULL,NULL,false,true,false),
        ('empty_filter','order',NULL,NULL,NULL,NULL,false,false,true)
    ) AS x(scenario,date_role,start_date,end_date,market_filter,mode_filter,cancel_only,unknown_only,empty_filter)
    LOOP
        WITH selected_orders AS MATERIALIZED (
            SELECT l.order_id,l.order_count,l.eligible_order_count,l.late_order_count,
                   l.on_schedule_order_count,l.early_order_count,l.cancelled_order_count,
                   l.consistent_cancelled_order_count,l.unknown_outcome_order_count,l.conflicting_outcome_order_count,
                   l.eligible_actual_shipping_days,l.eligible_scheduled_shipping_days,l.eligible_shipping_days_difference
            FROM mart.vw_logistics_order_base l
            WHERE NOT g.empty_filter
              AND (g.start_date IS NULL OR CASE WHEN g.date_role='shipping' THEN l.shipping_date ELSE l.order_date END >= g.start_date)
              AND (g.end_date IS NULL OR CASE WHEN g.date_role='shipping' THEN l.shipping_date ELSE l.order_date END < g.end_date)
              AND (g.market_filter IS NULL OR l.market=g.market_filter)
              AND (g.mode_filter IS NULL OR l.shipping_mode=g.mode_filter)
              AND (NOT g.cancel_only OR l.is_shipping_cancelled)
              AND (NOT g.unknown_only OR l.eligibility_status='UNKNOWN')
        ), l AS (
            SELECT coalesce(sum(order_count),0) AS orders,
                   coalesce(sum(eligible_order_count),0) AS eligible,
                   coalesce(sum(late_order_count),0) AS late,
                   coalesce(sum(on_schedule_order_count),0) AS on_time,
                   coalesce(sum(early_order_count),0) AS early,
                   coalesce(sum(cancelled_order_count),0) AS cancelled,
                   coalesce(sum(consistent_cancelled_order_count),0) AS consistent_cancelled,
                   coalesce(sum(unknown_outcome_order_count),0) AS unknown_n,
                   coalesce(sum(conflicting_outcome_order_count),0) AS conflict_n,
                   sum(eligible_actual_shipping_days) AS actual_days,
                   sum(eligible_scheduled_shipping_days) AS scheduled_days,
                   sum(eligible_shipping_days_difference) AS diff_days
            FROM selected_orders
        ), c AS (
            SELECT coalesce(sum(i.item_count),0) AS items, sum(i.quantity) AS qty,
                   sum(i.recorded_line_sales) AS sales, sum(i.recorded_discount_amount) AS discount,
                   sum(i.recorded_net_amount) AS net, sum(i.recorded_item_profit) AS profit
            FROM mart.vw_commercial_item_base i JOIN selected_orders s USING (order_id)
        )
        SELECT l.*,c.*,
               round(100.0*late/nullif(eligible,0),4) AS late_pct,
               round(100.0*cancelled/nullif(orders,0),4) AS cancel_pct,
               round(100.0*on_time/nullif(eligible,0),4) AS on_pct,
               round(100.0*early/nullif(eligible,0),4) AS early_pct,
               round(actual_days::numeric/nullif(eligible,0),6) AS avg_actual,
               round(scheduled_days::numeric/nullif(eligible,0),6) AS avg_scheduled,
               round(diff_days::numeric/nullif(eligible,0),6) AS avg_diff
        INTO a FROM l CROSS JOIN c;

        WITH selected_facts AS MATERIALIZED (
            SELECT f.order_id,f.is_shipping_cancelled,f.actual_shipping_calendar_days,
                   f.scheduled_shipping_days,f.shipping_days_difference,o.delivery_status_source AS outcome
            FROM warehouse.fact_order_fulfillment f
            LEFT JOIN warehouse.dim_date od ON od.date_key=f.order_date_key
            LEFT JOIN warehouse.dim_date sd ON sd.date_key=f.shipping_date_key
            LEFT JOIN warehouse.dim_destination d USING (destination_key)
            LEFT JOIN warehouse.dim_shipping_mode sm USING (shipping_mode_key)
            LEFT JOIN warehouse.dim_fulfillment_outcome o USING (fulfillment_outcome_key)
            WHERE NOT g.empty_filter
              AND (g.start_date IS NULL OR CASE WHEN g.date_role='shipping' THEN sd.full_date ELSE od.full_date END >= g.start_date)
              AND (g.end_date IS NULL OR CASE WHEN g.date_role='shipping' THEN sd.full_date ELSE od.full_date END < g.end_date)
              AND (g.market_filter IS NULL OR d.market=g.market_filter)
              AND (g.mode_filter IS NULL OR sm.shipping_mode=g.mode_filter)
              AND (NOT g.cancel_only OR f.is_shipping_cancelled)
              AND (NOT g.unknown_only OR f.fulfillment_outcome_key=0)
        ), l AS (
            SELECT count(*) AS orders,
                   count(*) FILTER (WHERE NOT is_shipping_cancelled) AS eligible,
                   count(*) FILTER (WHERE outcome='Late delivery') AS late,
                   count(*) FILTER (WHERE outcome='Shipping on time') AS on_time,
                   count(*) FILTER (WHERE outcome='Advance shipping') AS early,
                   count(*) FILTER (WHERE is_shipping_cancelled) AS cancelled,
                   count(*) FILTER (WHERE outcome='Shipping canceled') AS consistent_cancelled,
                   0::bigint AS unknown_n, 0::bigint AS conflict_n,
                   sum(actual_shipping_calendar_days) FILTER (WHERE NOT is_shipping_cancelled) AS actual_days,
                   sum(scheduled_shipping_days) FILTER (WHERE NOT is_shipping_cancelled) AS scheduled_days,
                   sum(shipping_days_difference) FILTER (WHERE NOT is_shipping_cancelled) AS diff_days,
                   round(avg(actual_shipping_calendar_days) FILTER (WHERE NOT is_shipping_cancelled),6) AS avg_actual,
                   round(avg(scheduled_shipping_days) FILTER (WHERE NOT is_shipping_cancelled),6) AS avg_scheduled,
                   round(avg(shipping_days_difference) FILTER (WHERE NOT is_shipping_cancelled),6) AS avg_diff
            FROM selected_facts
        ), c AS (
            SELECT count(*) AS items, sum(i.quantity) AS qty,
                   sum(i.recorded_line_sales) AS sales, sum(i.recorded_discount_amount) AS discount,
                   sum(i.recorded_net_amount) AS net, sum(i.recorded_item_profit) AS profit
            FROM warehouse.fact_order_item i JOIN selected_facts s USING (order_id)
        )
        SELECT l.*,c.*,
               round(100.0*late/nullif(eligible,0),4) AS late_pct,
               round(100.0*cancelled/nullif(orders,0),4) AS cancel_pct,
               round(100.0*on_time/nullif(eligible,0),4) AS on_pct,
               round(100.0*early/nullif(eligible,0),4) AS early_pct
        INTO e FROM l CROSS JOIN c;

        IF ROW(a.orders,a.eligible,a.late,a.on_time,a.early,a.cancelled,a.consistent_cancelled,a.unknown_n,a.conflict_n,
               a.actual_days,a.scheduled_days,a.diff_days,a.items,a.qty,
               a.late_pct,a.cancel_pct,a.on_pct,a.early_pct,a.avg_actual,a.avg_scheduled,a.avg_diff)
           IS DISTINCT FROM
           ROW(e.orders,e.eligible,e.late,e.on_time,e.early,e.cancelled,e.consistent_cancelled,e.unknown_n,e.conflict_n,
               e.actual_days,e.scheduled_days,e.diff_days,e.items,e.qty,
               e.late_pct,e.cancel_pct,e.on_pct,e.early_pct,e.avg_actual,e.avg_scheduled,e.avg_diff)
           OR NOT (
              (CASE WHEN a.sales IS NULL OR e.sales IS NULL THEN a.sales IS NOT DISTINCT FROM e.sales ELSE abs(a.sales-e.sales)<=tol END)
              AND (CASE WHEN a.discount IS NULL OR e.discount IS NULL THEN a.discount IS NOT DISTINCT FROM e.discount ELSE abs(a.discount-e.discount)<=tol END)
              AND (CASE WHEN a.net IS NULL OR e.net IS NULL THEN a.net IS NOT DISTINCT FROM e.net ELSE abs(a.net-e.net)<=tol END)
              AND (CASE WHEN a.profit IS NULL OR e.profit IS NULL THEN a.profit IS NOT DISTINCT FROM e.profit ELSE abs(a.profit-e.profit)<=tol END)
           ) THEN RAISE EXCEPTION 'Filtered mart/fact mismatch: %',g.scenario; END IF;
        IF a.orders <> a.eligible+a.consistent_cancelled+a.unknown_n+a.conflict_n
           OR a.eligible <> a.late+a.on_time+a.early
           OR a.diff_days IS DISTINCT FROM (a.actual_days-a.scheduled_days) THEN
            RAISE EXCEPTION 'Population/duration identity failed: %',g.scenario;
        END IF;
        IF a.eligible=0 AND (a.late_pct IS NOT NULL OR a.on_pct IS NOT NULL OR a.early_pct IS NOT NULL
            OR a.avg_actual IS NOT NULL OR a.avg_scheduled IS NOT NULL OR a.avg_diff IS NOT NULL
            OR a.actual_days IS NOT NULL OR a.scheduled_days IS NOT NULL OR a.diff_days IS NOT NULL) THEN
            RAISE EXCEPTION 'Zero eligible population contract failed: %',g.scenario;
        END IF;
        IF a.orders=0 AND (a.cancel_pct IS NOT NULL OR a.items<>0 OR a.qty IS NOT NULL
             OR a.sales IS NOT NULL OR a.discount IS NOT NULL OR a.net IS NOT NULL OR a.profit IS NOT NULL) THEN
            RAISE EXCEPTION 'Empty population contract failed: %',g.scenario;
        END IF;
        IF g.scenario='all_history' THEN
            -- Historical core/source references: Phase 4 committed evidence (not a new CSV read).
            IF ROW(a.orders,a.eligible,a.late,a.on_time,a.early,a.cancelled,a.consistent_cancelled,a.unknown_n,a.conflict_n,
                   a.actual_days,a.scheduled_days,a.diff_days,a.items,a.qty)
               IS DISTINCT FROM ROW(65752,62897,36048,11722,15127,2855,2855,0,0,220235,184642,35593,180519,384079)
               OR NOT coalesce(abs(a.sales-36784735.013379842)<=tol AND abs(a.discount-3730378.4025925691)<=tol
                  AND abs(a.net-33054402.3802166134)<=tol AND abs(a.profit-3966902.974050357)<=tol,false) THEN
                RAISE EXCEPTION 'Historical source/core reference mismatch';
            END IF;
            -- Tie the deployed overall views directly to the validated base results.
            IF (SELECT count(*) FROM mart.vw_logistics_kpi_overall)<>1
               OR NOT EXISTS (
                   SELECT 1 FROM mart.vw_logistics_kpi_overall v
                   WHERE ROW(v.total_orders,v.eligible_orders,v.late_orders,v.on_schedule_orders,v.early_orders,
                             v.cancelled_orders,v.consistent_cancelled_orders,v.unknown_outcome_orders,v.conflicting_outcome_orders,
                             v.total_actual_shipping_days,v.total_scheduled_shipping_days,v.total_shipping_days_difference,
                             v.late_fulfillment_rate_pct,v.cancellation_rate_pct,v.on_schedule_rate_pct,v.early_fulfillment_rate_pct,
                             v.avg_actual_shipping_days,v.avg_scheduled_shipping_days,v.avg_shipping_days_difference)
                         IS NOT DISTINCT FROM
                         ROW(a.orders,a.eligible,a.late,a.on_time,a.early,a.cancelled,a.consistent_cancelled,a.unknown_n,a.conflict_n,
                             a.actual_days,a.scheduled_days,a.diff_days,a.late_pct,a.cancel_pct,a.on_pct,a.early_pct,
                             a.avg_actual,a.avg_scheduled,a.avg_diff)
               ) OR (SELECT count(*) FROM mart.vw_commercial_kpi_overall)<>1
               OR NOT EXISTS (
                   SELECT 1 FROM mart.vw_commercial_kpi_overall v
                   WHERE ROW(v.total_order_items,v.total_quantity) IS NOT DISTINCT FROM ROW(a.items,a.qty)
                     AND abs(v.total_recorded_line_sales-a.sales)<=tol
                     AND abs(v.total_recorded_discount_amount-a.discount)<=tol
                     AND abs(v.total_recorded_net_amount-a.net)<=tol
                     AND abs(v.total_recorded_item_profit-a.profit)<=tol
               ) THEN RAISE EXCEPTION 'Deployed overall KPI views disagree with validated base results'; END IF;
        ELSIF g.scenario='cancelled_only' AND ROW(a.orders,a.eligible,a.items,a.cancel_pct) IS DISTINCT FROM ROW(2855,0,7754,100.0000) THEN
            RAISE EXCEPTION 'Cancelled cross-mart population mismatch';
        ELSIF g.scenario IN ('empty_filter','unknown_outcome_only') AND a.orders<>0 THEN
            RAISE EXCEPTION 'Expected empty snapshot population: %',g.scenario;
        ELSIF g.scenario NOT IN ('all_history','cancelled_only','empty_filter','unknown_outcome_only') AND (a.orders=0 OR a.items=0) THEN
            RAISE EXCEPTION 'Representative filter matched no data: %',g.scenario;
        END IF;
        RAISE NOTICE 'PASS: % | orders=% eligible=% late=% items=% qty=% late_pct=%',
            g.scenario,a.orders,a.eligible,a.late,a.items,a.qty,a.late_pct;
    END LOOP;

END;
$test$;

\echo VALIDATION: fanout
DO $test$
DECLARE
    r record;
BEGIN
    -- Pre-aggregate item rows to parent order before joining to order measures.
    -- A deliberately unsafe raw join is measured only as a diagnostic, not a KPI.
    WITH items_per_order AS (
        SELECT order_id,count(*) AS items,sum(quantity) AS qty
        FROM mart.vw_commercial_item_base GROUP BY order_id
    )
    SELECT count(*) AS joined_orders,sum(l.order_count) AS orders,
           sum(l.eligible_order_count) AS eligible,sum(l.late_order_count) AS late,
           sum(c.items) AS items,sum(c.qty) AS qty
    INTO r FROM mart.vw_logistics_order_base l JOIN items_per_order c USING (order_id);
    IF ROW(r.joined_orders,r.orders,r.eligible,r.late,r.items,r.qty)
       IS DISTINCT FROM ROW(65752,65752,62897,36048,180519,384079) THEN
        RAISE EXCEPTION 'Safe pre-aggregated join reconciliation failed';
    END IF;
    WITH l AS MATERIALIZED (
        SELECT order_id,order_count,late_order_count FROM mart.vw_logistics_order_base
    ), c AS MATERIALIZED (
        SELECT order_id FROM mart.vw_commercial_item_base
    )
    SELECT count(*) AS joined_rows,sum(l.order_count) AS repeated_orders,
           sum(l.late_order_count) AS repeated_late
    INTO r FROM l JOIN c USING (order_id);
    IF r.joined_rows<>180519 OR r.repeated_orders<>180519 OR r.repeated_late<=36048 THEN
        RAISE EXCEPTION 'Unexpected raw-join demonstration result: %',r;
    END IF;
    RAISE NOTICE 'PASS: safe order-grain join; raw join would repeat orders=% and late components=% (NOT KPIs)',r.repeated_orders,r.repeated_late;

END;
$test$;

\echo VALIDATION: weighted
DO $test$
DECLARE
    r record;
    a record;
BEGIN
    -- Weighted rollups: deliberately use all 92 disjoint region/mode groups.
    SELECT count(*) AS groups,sum(total_orders) AS orders,sum(eligible_orders) AS eligible,
           sum(late_orders) AS late,sum(cancelled_orders) AS cancelled,
           sum(on_schedule_orders) AS on_time,sum(early_orders) AS early,
           sum(total_actual_shipping_days) AS actual_days,sum(total_scheduled_shipping_days) AS scheduled_days,
           sum(total_shipping_days_difference) AS diff_days,
           round(avg(late_fulfillment_rate_pct),4) AS unweighted_late_pct
    INTO r FROM mart.vw_logistics_kpi_region_mode;
    SELECT * INTO a FROM mart.vw_logistics_kpi_overall;
    IF r.groups<>92 OR ROW(r.orders,r.eligible,r.late,r.cancelled,r.on_time,r.early,r.actual_days,r.scheduled_days,r.diff_days)
       IS DISTINCT FROM ROW(a.total_orders,a.eligible_orders,a.late_orders,a.cancelled_orders,a.on_schedule_orders,a.early_orders,
           a.total_actual_shipping_days,a.total_scheduled_shipping_days,a.total_shipping_days_difference)
       OR ROW(round(100.0*r.late/nullif(r.eligible,0),4),round(100.0*r.cancelled/nullif(r.orders,0),4),
              round(100.0*r.on_time/nullif(r.eligible,0),4),round(100.0*r.early/nullif(r.eligible,0),4),
              round(r.actual_days::numeric/nullif(r.eligible,0),6),round(r.scheduled_days::numeric/nullif(r.eligible,0),6),
              round(r.diff_days::numeric/nullif(r.eligible,0),6))
          IS DISTINCT FROM ROW(a.late_fulfillment_rate_pct,a.cancellation_rate_pct,a.on_schedule_rate_pct,a.early_fulfillment_rate_pct,
              a.avg_actual_shipping_days,a.avg_scheduled_shipping_days,a.avg_shipping_days_difference) THEN
        RAISE EXCEPTION 'Weighted logistics rollup mismatch';
    END IF;
    RAISE NOTICE 'PASS: weighted rollup from 92 groups; weighted late_pct=%; unweighted group mean=% (not global KPI)',a.late_fulfillment_rate_pct,r.unweighted_late_pct;

END;
$test$;

\echo VALIDATION: product_membership
DO $test$
DECLARE
    a record;
    e record;
BEGIN
    -- Product filter must select distinct parents, not count items as orders.
    -- Category 13 is a separate entity from category 37 despite the same label.
    WITH members AS MATERIALIZED (
        SELECT DISTINCT order_id FROM mart.vw_commercial_item_base WHERE category_id=13
    )
    SELECT count(*) AS orders,coalesce(sum(l.late_order_count),0) AS late
    INTO a FROM mart.vw_logistics_order_base l JOIN members USING (order_id);
    SELECT count(DISTINCT i.order_id) AS orders,
           count(DISTINCT i.order_id) FILTER (WHERE o.delivery_status_source='Late delivery') AS late,
           count(*) AS items
    INTO e FROM warehouse.fact_order_item i JOIN warehouse.dim_product p USING (product_key)
    JOIN warehouse.fact_order_fulfillment f USING (order_id)
    JOIN warehouse.dim_fulfillment_outcome o ON o.fulfillment_outcome_key=f.fulfillment_outcome_key
    WHERE p.category_id=13;
    IF ROW(a.orders,a.late) IS DISTINCT FROM ROW(e.orders,e.late) OR e.items<>1127 THEN
        RAISE EXCEPTION 'Category 13 distinct-parent membership mismatch';
    END IF;
    RAISE NOTICE 'PASS: explicit category 13 parent membership | distinct orders=% late=% matching items=%',a.orders,a.late,e.items;
    RAISE NOTICE 'PHASE 5.7 INTEGRATED MART RECONCILIATION: PASS';
END;
$test$;

-- Compact evidence only: no individual order or customer identifiers.
SELECT total_orders,eligible_orders,late_orders,cancelled_orders,late_fulfillment_rate_pct,
       cancellation_rate_pct,avg_actual_shipping_days,avg_scheduled_shipping_days,avg_shipping_days_difference
FROM mart.vw_logistics_kpi_overall;
SELECT * FROM mart.vw_commercial_kpi_overall;
ROLLBACK;
