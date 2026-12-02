-- ShipSense 360 | V3.0 | Step 5.6C | P04 memory experiment
-- A = 4 MiB work_mem; B = 16 MiB work_mem. No persistent configuration changes.
-- Same committed P04 SELECT, same snapshot, same EXPLAIN options.
-- Verify full output equality first (also serves as an unmeasured warm-up).
-- Interleave measured runs in AB / BA / AB order; no cache flushing.
-- Hash memory also depends on hash_mem_multiplier; record it, do not change it.
-- Run with psql -X -v ON_ERROR_STOP=1 -P pager=off -f <file> -o <output>.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '120s';
SET LOCAL lock_timeout = '5s';

DO $guard$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
END;
$guard$;

\qecho EXPERIMENT: Session and original settings
SELECT current_database() AS database_name,
       current_setting('server_version') AS server_version,
       current_setting('transaction_read_only') AS read_only,
       current_setting('transaction_isolation') AS isolation_level,
       clock_timestamp() AS captured_at;
SELECT name, setting, unit, source
FROM pg_settings
WHERE name IN ('work_mem','hash_mem_multiplier','block_size','shared_buffers',
               'effective_cache_size','max_parallel_workers_per_gather',
               'max_parallel_workers','jit','track_io_timing','random_page_cost',
               'seq_page_cost','default_statistics_target','enable_hashagg',
               'enable_seqscan','enable_bitmapscan','enable_indexscan',
               'enable_hashjoin','enable_nestloop','enable_mergejoin')
ORDER BY name;

\qecho EXPERIMENT: Full result equality and snapshot checks (unmeasured warm-up)
DO $validate$
DECLARE
    query_sql CONSTANT text := $query$
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start
$query$;
    wrapped_sql text;
    result_a jsonb;
    result_b jsonb;
    n_a bigint;
    n_b bigint;
    unique_a bigint;
    unique_b bigint;
    pass_a bigint;
    pass_b bigint;
    orders_a numeric;
    orders_b numeric;
    items_a numeric;
    items_b numeric;
    qty_a numeric;
    qty_b numeric;
BEGIN
    -- Aggregate ordered result rows for exact, NULL-safe comparison.
    -- All P04 result measures are integer/numeric or text/date, not floats.
    wrapped_sql := 'SELECT jsonb_agg(to_jsonb(r) ORDER BY r.order_month_start),
        count(*), count(DISTINCT order_month_start),
        count(*) FILTER (WHERE composition_reconciliation = ''PASS''),
        sum(parent_orders), sum(item_rows), sum(quantity)
        FROM (' || query_sql || ') AS r';

    PERFORM set_config('work_mem', '4MB', true);
    EXECUTE wrapped_sql INTO result_a, n_a, unique_a, pass_a,
                             orders_a, items_a, qty_a;
    PERFORM set_config('work_mem', '16MB', true);
    EXECUTE wrapped_sql INTO result_b, n_b, unique_b, pass_b,
                             orders_b, items_b, qty_b;

    IF result_a IS DISTINCT FROM result_b THEN
        RAISE EXCEPTION 'P04 output mismatch between A and B';
    END IF;
    IF ROW(n_a, unique_a, pass_a, orders_a, items_a, qty_a)
        IS DISTINCT FROM ROW(37::bigint, 37::bigint, 37::bigint,
                             65752::numeric, 180519::numeric, 384079::numeric)
       OR ROW(n_b, unique_b, pass_b, orders_b, items_b, qty_b)
        IS DISTINCT FROM ROW(37::bigint, 37::bigint, 37::bigint,
                             65752::numeric, 180519::numeric, 384079::numeric) THEN
        RAISE EXCEPTION 'P04 snapshot or composition reconciliation mismatch';
    END IF;
    RAISE NOTICE 'PASS: exact equality of all 37 monthly P04 result rows at 4MB and 16MB';
    RAISE NOTICE 'PASS: 37 unique months, 37 composition checks, 65752 orders, 180519 items, 384079 quantity in both conditions';
END;
$validate$;

\qecho P04 CONDITION A RUN 1: work_mem=4MB
SET LOCAL work_mem = '4MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho P04 CONDITION B RUN 1: work_mem=16MB
SET LOCAL work_mem = '16MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho P04 CONDITION B RUN 2: work_mem=16MB
SET LOCAL work_mem = '16MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho P04 CONDITION A RUN 2: work_mem=4MB
SET LOCAL work_mem = '4MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho P04 CONDITION A RUN 3: work_mem=4MB
SET LOCAL work_mem = '4MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho P04 CONDITION B RUN 3: work_mem=16MB
SET LOCAL work_mem = '16MB';
SHOW work_mem;
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH per_order AS (
    SELECT order_month_start,order_id,count(*) AS items,sum(quantity) AS units
    FROM mart.vw_commercial_item_base
    GROUP BY order_month_start,order_id
), monthly AS (
    SELECT order_month_start,count(*) AS parent_orders,
           sum(items) AS item_rows,sum(units) AS quantity,
           count(*) FILTER (WHERE items=1) AS single_item_orders,
           count(*) FILTER (WHERE units=1) AS single_unit_orders,
           max(items) AS max_items_per_order
    FROM per_order GROUP BY order_month_start
)
SELECT m.order_month_start,l.total_orders,m.parent_orders,m.item_rows,m.quantity,
       round(m.item_rows/nullif(m.parent_orders,0),4) AS items_per_order,
       round(100.0*m.single_item_orders/nullif(m.parent_orders,0),4) AS single_item_order_pct,
       round(100.0*m.single_unit_orders/nullif(m.parent_orders,0),4) AS single_unit_order_pct,
       m.max_items_per_order,
       CASE WHEN m.parent_orders=l.total_orders AND m.item_rows=c.total_order_items
                 AND m.quantity=c.total_quantity THEN 'PASS' ELSE 'FAIL' END AS composition_reconciliation
FROM monthly m JOIN mart.vw_logistics_kpi_monthly l USING(order_month_start)
JOIN mart.vw_commercial_kpi_monthly c USING(order_month_start)
ORDER BY m.order_month_start;

\qecho STEP 5.6C P04 MEMORY EXPERIMENT COMPLETE (review measured plans before adopting)
ROLLBACK;
\qecho EXPERIMENT: Restored session work_mem after rollback
SHOW work_mem;
