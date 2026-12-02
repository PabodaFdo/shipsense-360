-- ShipSense 360 | V3.0 | Step 5.6A | Read-only performance baseline
-- P01-P04 reproduce committed portfolio queries; P05-P06 are selective probes.
-- No DDL, DML, ANALYZE maintenance, cache flushing or planner overrides.
-- EXPLAIN ANALYZE executes the SELECT but does not return its business rows.
-- Three observed executions per query; first run is not guaranteed cold.
-- TIMING OFF avoids per-node clock overhead; total execution time is retained.
-- Compare only equivalent queries under comparable settings and workload.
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

\qecho BASELINE: Session metadata
SELECT current_database() AS database_name,
       current_setting('server_version') AS server_version,
       current_setting('transaction_read_only') AS read_only,
       current_setting('transaction_isolation') AS isolation_level,
       clock_timestamp() AS captured_at;

\qecho BASELINE: Planner and resource settings (observed, not modified)
SELECT name, setting, unit, source
FROM pg_settings
WHERE name IN ('shared_buffers','work_mem','effective_cache_size',
               'random_page_cost','seq_page_cost','effective_io_concurrency',
               'max_parallel_workers_per_gather','max_parallel_workers',
               'jit','track_io_timing','default_statistics_target',
               'enable_seqscan','enable_indexscan','enable_bitmapscan',
               'enable_hashjoin','enable_nestloop','enable_mergejoin',
               'enable_hashagg','statement_timeout','lock_timeout')
ORDER BY name;

\qecho BASELINE: Warehouse index inventory
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes WHERE schemaname = 'warehouse'
ORDER BY tablename,indexname;

\qecho BASELINE: Warehouse index size, status and cumulative usage
SELECT s.relname AS table_name, s.indexrelname AS index_name,
       i.indisprimary AS is_primary, i.indisunique AS is_unique,
       i.indisvalid AS is_valid, i.indisready AS is_ready,
       pg_relation_size(s.indexrelid) AS index_bytes, s.idx_scan
FROM pg_stat_user_indexes s
JOIN pg_index i ON i.indexrelid = s.indexrelid
WHERE s.schemaname = 'warehouse'
ORDER BY s.relname,s.indexrelname;

\qecho BASELINE: Warehouse table statistics and sizes (estimates/counters)
SELECT relname, n_live_tup, n_dead_tup, n_mod_since_analyze,
       last_analyze, last_autoanalyze,
       pg_relation_size(relid) AS heap_bytes,
       pg_indexes_size(relid) AS indexes_bytes,
       pg_total_relation_size(relid) AS total_bytes
FROM pg_stat_user_tables WHERE schemaname = 'warehouse'
ORDER BY relname;

-- The first execution may already benefit from earlier queries/cache state.
-- Record all three execution times, median and range; inspect buffer/temp use.
-- Estimated cost is not milliseconds. Do not interpret idx_scan as this run's count.

-- P01: BQ-01 complete monthly cross-mart report (37 rows)
\qecho P01 ESTIMATED PLAN: BQ-01 complete monthly cross-mart report (37 rows)
EXPLAIN (COSTS ON, SETTINGS ON)
SELECT l.order_month_start,
       l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.unknown_outcome_orders,
       l.conflicting_outcome_orders,
       c.total_order_items, c.total_quantity,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       CASE WHEN EXTRACT(YEAR FROM l.order_month_start) = 2018
            THEN 'Partial reporting year' ELSE 'Observed historical month' END AS coverage_note
FROM mart.vw_logistics_kpi_monthly AS l
JOIN mart.vw_commercial_kpi_monthly AS c USING (order_month_start)
ORDER BY l.order_month_start;

\qecho P01 ACTUAL RUN 1: BQ-01 complete monthly cross-mart report (37 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT l.order_month_start,
       l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.unknown_outcome_orders,
       l.conflicting_outcome_orders,
       c.total_order_items, c.total_quantity,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       CASE WHEN EXTRACT(YEAR FROM l.order_month_start) = 2018
            THEN 'Partial reporting year' ELSE 'Observed historical month' END AS coverage_note
FROM mart.vw_logistics_kpi_monthly AS l
JOIN mart.vw_commercial_kpi_monthly AS c USING (order_month_start)
ORDER BY l.order_month_start;

\qecho P01 ACTUAL RUN 2: BQ-01 complete monthly cross-mart report (37 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT l.order_month_start,
       l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.unknown_outcome_orders,
       l.conflicting_outcome_orders,
       c.total_order_items, c.total_quantity,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       CASE WHEN EXTRACT(YEAR FROM l.order_month_start) = 2018
            THEN 'Partial reporting year' ELSE 'Observed historical month' END AS coverage_note
FROM mart.vw_logistics_kpi_monthly AS l
JOIN mart.vw_commercial_kpi_monthly AS c USING (order_month_start)
ORDER BY l.order_month_start;

\qecho P01 ACTUAL RUN 3: BQ-01 complete monthly cross-mart report (37 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT l.order_month_start,
       l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.unknown_outcome_orders,
       l.conflicting_outcome_orders,
       c.total_order_items, c.total_quantity,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       CASE WHEN EXTRACT(YEAR FROM l.order_month_start) = 2018
            THEN 'Partial reporting year' ELSE 'Observed historical month' END AS coverage_note
FROM mart.vw_logistics_kpi_monthly AS l
JOIN mart.vw_commercial_kpi_monthly AS c USING (order_month_start)
ORDER BY l.order_month_start;

-- P02: BQ-07 category ranking (51 rows)
\qecho P02 ESTIMATED PLAN: BQ-07 category ranking (51 rows)
EXPLAIN (COSTS ON, SETTINGS ON)
SELECT category_id, category_name, total_order_items, total_quantity,
       round(total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       round(total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       dense_rank() OVER (ORDER BY total_recorded_line_sales DESC NULLS LAST) AS sales_rank
FROM mart.vw_commercial_kpi_category
ORDER BY sales_rank, category_id;

\qecho P02 ACTUAL RUN 1: BQ-07 category ranking (51 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT category_id, category_name, total_order_items, total_quantity,
       round(total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       round(total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       dense_rank() OVER (ORDER BY total_recorded_line_sales DESC NULLS LAST) AS sales_rank
FROM mart.vw_commercial_kpi_category
ORDER BY sales_rank, category_id;

\qecho P02 ACTUAL RUN 2: BQ-07 category ranking (51 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT category_id, category_name, total_order_items, total_quantity,
       round(total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       round(total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       dense_rank() OVER (ORDER BY total_recorded_line_sales DESC NULLS LAST) AS sales_rank
FROM mart.vw_commercial_kpi_category
ORDER BY sales_rank, category_id;

\qecho P02 ACTUAL RUN 3: BQ-07 category ranking (51 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT category_id, category_name, total_order_items, total_quantity,
       round(total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       round(total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       dense_rank() OVER (ORDER BY total_recorded_line_sales DESC NULLS LAST) AS sales_rank
FROM mart.vw_commercial_kpi_category
ORDER BY sales_rank, category_id;

-- P03: BQ-13 regional shipping-mode review (92 rows)
\qecho P03 ESTIMATED PLAN: BQ-13 regional shipping-mode review (92 rows)
EXPLAIN (COSTS ON, SETTINGS ON)
WITH groups AS (
    SELECT *, 100.0*late_orders/nullif(eligible_orders,0) AS exact_rate
    FROM mart.vw_logistics_kpi_region_mode
), reference AS (
    SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY eligible_orders)
           FILTER (WHERE eligible_orders > 0) AS lower_quartile_eligible,
           100.0*sum(late_orders)/nullif(sum(eligible_orders),0) AS overall_rate
    FROM groups
), ranked AS (
    SELECT g.*, r.lower_quartile_eligible, r.overall_rate,
           rank() OVER (ORDER BY late_orders DESC) AS late_volume_rank,
           CASE WHEN eligible_orders > 0 THEN rank() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank,
           row_number() OVER (ORDER BY late_orders DESC, market,order_region,shipping_mode_key) AS review_sequence
    FROM groups g CROSS JOIN reference r
)
SELECT market,order_region,shipping_mode,total_orders,eligible_orders,late_orders,
       round(exact_rate,4) AS late_rate_pct, late_volume_rank, late_rate_rank,
       round(overall_rate,4) AS overall_late_rate_pct,
       round(exact_rate-overall_rate,4) AS difference_vs_overall_pp,
       lower_quartile_eligible, unknown_outcome_orders, conflicting_outcome_orders,
       CASE WHEN eligible_orders=0 THEN 'No eligible orders'
            WHEN eligible_orders<=lower_quartile_eligible THEN 'Lower-quartile population'
            ELSE 'Above lower quartile' END AS population_note,
       CASE WHEN exact_rate IS NULL THEN 'Rate undefined'
            WHEN exact_rate > overall_rate THEN 'Above overall rate'
            WHEN exact_rate < overall_rate THEN 'Below overall rate'
            ELSE 'Equal to overall rate' END AS rate_comparison,
       review_sequence
FROM ranked ORDER BY review_sequence;

\qecho P03 ACTUAL RUN 1: BQ-13 regional shipping-mode review (92 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH groups AS (
    SELECT *, 100.0*late_orders/nullif(eligible_orders,0) AS exact_rate
    FROM mart.vw_logistics_kpi_region_mode
), reference AS (
    SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY eligible_orders)
           FILTER (WHERE eligible_orders > 0) AS lower_quartile_eligible,
           100.0*sum(late_orders)/nullif(sum(eligible_orders),0) AS overall_rate
    FROM groups
), ranked AS (
    SELECT g.*, r.lower_quartile_eligible, r.overall_rate,
           rank() OVER (ORDER BY late_orders DESC) AS late_volume_rank,
           CASE WHEN eligible_orders > 0 THEN rank() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank,
           row_number() OVER (ORDER BY late_orders DESC, market,order_region,shipping_mode_key) AS review_sequence
    FROM groups g CROSS JOIN reference r
)
SELECT market,order_region,shipping_mode,total_orders,eligible_orders,late_orders,
       round(exact_rate,4) AS late_rate_pct, late_volume_rank, late_rate_rank,
       round(overall_rate,4) AS overall_late_rate_pct,
       round(exact_rate-overall_rate,4) AS difference_vs_overall_pp,
       lower_quartile_eligible, unknown_outcome_orders, conflicting_outcome_orders,
       CASE WHEN eligible_orders=0 THEN 'No eligible orders'
            WHEN eligible_orders<=lower_quartile_eligible THEN 'Lower-quartile population'
            ELSE 'Above lower quartile' END AS population_note,
       CASE WHEN exact_rate IS NULL THEN 'Rate undefined'
            WHEN exact_rate > overall_rate THEN 'Above overall rate'
            WHEN exact_rate < overall_rate THEN 'Below overall rate'
            ELSE 'Equal to overall rate' END AS rate_comparison,
       review_sequence
FROM ranked ORDER BY review_sequence;

\qecho P03 ACTUAL RUN 2: BQ-13 regional shipping-mode review (92 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH groups AS (
    SELECT *, 100.0*late_orders/nullif(eligible_orders,0) AS exact_rate
    FROM mart.vw_logistics_kpi_region_mode
), reference AS (
    SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY eligible_orders)
           FILTER (WHERE eligible_orders > 0) AS lower_quartile_eligible,
           100.0*sum(late_orders)/nullif(sum(eligible_orders),0) AS overall_rate
    FROM groups
), ranked AS (
    SELECT g.*, r.lower_quartile_eligible, r.overall_rate,
           rank() OVER (ORDER BY late_orders DESC) AS late_volume_rank,
           CASE WHEN eligible_orders > 0 THEN rank() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank,
           row_number() OVER (ORDER BY late_orders DESC, market,order_region,shipping_mode_key) AS review_sequence
    FROM groups g CROSS JOIN reference r
)
SELECT market,order_region,shipping_mode,total_orders,eligible_orders,late_orders,
       round(exact_rate,4) AS late_rate_pct, late_volume_rank, late_rate_rank,
       round(overall_rate,4) AS overall_late_rate_pct,
       round(exact_rate-overall_rate,4) AS difference_vs_overall_pp,
       lower_quartile_eligible, unknown_outcome_orders, conflicting_outcome_orders,
       CASE WHEN eligible_orders=0 THEN 'No eligible orders'
            WHEN eligible_orders<=lower_quartile_eligible THEN 'Lower-quartile population'
            ELSE 'Above lower quartile' END AS population_note,
       CASE WHEN exact_rate IS NULL THEN 'Rate undefined'
            WHEN exact_rate > overall_rate THEN 'Above overall rate'
            WHEN exact_rate < overall_rate THEN 'Below overall rate'
            ELSE 'Equal to overall rate' END AS rate_comparison,
       review_sequence
FROM ranked ORDER BY review_sequence;

\qecho P03 ACTUAL RUN 3: BQ-13 regional shipping-mode review (92 rows)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
WITH groups AS (
    SELECT *, 100.0*late_orders/nullif(eligible_orders,0) AS exact_rate
    FROM mart.vw_logistics_kpi_region_mode
), reference AS (
    SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY eligible_orders)
           FILTER (WHERE eligible_orders > 0) AS lower_quartile_eligible,
           100.0*sum(late_orders)/nullif(sum(eligible_orders),0) AS overall_rate
    FROM groups
), ranked AS (
    SELECT g.*, r.lower_quartile_eligible, r.overall_rate,
           rank() OVER (ORDER BY late_orders DESC) AS late_volume_rank,
           CASE WHEN eligible_orders > 0 THEN rank() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank,
           row_number() OVER (ORDER BY late_orders DESC, market,order_region,shipping_mode_key) AS review_sequence
    FROM groups g CROSS JOIN reference r
)
SELECT market,order_region,shipping_mode,total_orders,eligible_orders,late_orders,
       round(exact_rate,4) AS late_rate_pct, late_volume_rank, late_rate_rank,
       round(overall_rate,4) AS overall_late_rate_pct,
       round(exact_rate-overall_rate,4) AS difference_vs_overall_pp,
       lower_quartile_eligible, unknown_outcome_orders, conflicting_outcome_orders,
       CASE WHEN eligible_orders=0 THEN 'No eligible orders'
            WHEN eligible_orders<=lower_quartile_eligible THEN 'Lower-quartile population'
            ELSE 'Above lower quartile' END AS population_note,
       CASE WHEN exact_rate IS NULL THEN 'Rate undefined'
            WHEN exact_rate > overall_rate THEN 'Above overall rate'
            WHEN exact_rate < overall_rate THEN 'Below overall rate'
            ELSE 'Equal to overall rate' END AS rate_comparison,
       review_sequence
FROM ranked ORDER BY review_sequence;

-- P04: BQ-01 order composition diagnostic (37 rows)
\qecho P04 ESTIMATED PLAN: BQ-01 order composition diagnostic (37 rows)
EXPLAIN (COSTS ON, SETTINGS ON)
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

\qecho P04 ACTUAL RUN 1: BQ-01 order composition diagnostic (37 rows)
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

\qecho P04 ACTUAL RUN 2: BQ-01 order composition diagnostic (37 rows)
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

\qecho P04 ACTUAL RUN 3: BQ-01 order composition diagnostic (37 rows)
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

-- P05: Selective logistics order-date filter (one summary row)
\qecho P05 ESTIMATED PLAN: Selective logistics order-date filter (one summary row)
EXPLAIN (COSTS ON, SETTINGS ON)
SELECT COALESCE(SUM(order_count),0) AS total_orders,
       COALESCE(SUM(eligible_order_count),0) AS eligible_orders,
       COALESCE(SUM(late_order_count),0) AS late_orders,
       ROUND(100.0 * SUM(late_order_count)
             / NULLIF(SUM(eligible_order_count),0),4) AS late_rate_pct
FROM mart.vw_logistics_order_base
WHERE order_date = DATE '2017-01-15';

\qecho P05 ACTUAL RUN 1: Selective logistics order-date filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(order_count),0) AS total_orders,
       COALESCE(SUM(eligible_order_count),0) AS eligible_orders,
       COALESCE(SUM(late_order_count),0) AS late_orders,
       ROUND(100.0 * SUM(late_order_count)
             / NULLIF(SUM(eligible_order_count),0),4) AS late_rate_pct
FROM mart.vw_logistics_order_base
WHERE order_date = DATE '2017-01-15';

\qecho P05 ACTUAL RUN 2: Selective logistics order-date filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(order_count),0) AS total_orders,
       COALESCE(SUM(eligible_order_count),0) AS eligible_orders,
       COALESCE(SUM(late_order_count),0) AS late_orders,
       ROUND(100.0 * SUM(late_order_count)
             / NULLIF(SUM(eligible_order_count),0),4) AS late_rate_pct
FROM mart.vw_logistics_order_base
WHERE order_date = DATE '2017-01-15';

\qecho P05 ACTUAL RUN 3: Selective logistics order-date filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(order_count),0) AS total_orders,
       COALESCE(SUM(eligible_order_count),0) AS eligible_orders,
       COALESCE(SUM(late_order_count),0) AS late_orders,
       ROUND(100.0 * SUM(late_order_count)
             / NULLIF(SUM(eligible_order_count),0),4) AS late_rate_pct
FROM mart.vw_logistics_order_base
WHERE order_date = DATE '2017-01-15';

-- P06: Selective commercial product filter (one summary row)
\qecho P06 ESTIMATED PLAN: Selective commercial product filter (one summary row)
EXPLAIN (COSTS ON, SETTINGS ON)
SELECT COALESCE(SUM(item_count),0) AS total_order_items,
       SUM(quantity) AS total_quantity,
       SUM(recorded_line_sales) AS total_recorded_line_sales,
       SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
WHERE product_id = 208;

\qecho P06 ACTUAL RUN 1: Selective commercial product filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(item_count),0) AS total_order_items,
       SUM(quantity) AS total_quantity,
       SUM(recorded_line_sales) AS total_recorded_line_sales,
       SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
WHERE product_id = 208;

\qecho P06 ACTUAL RUN 2: Selective commercial product filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(item_count),0) AS total_order_items,
       SUM(quantity) AS total_quantity,
       SUM(recorded_line_sales) AS total_recorded_line_sales,
       SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
WHERE product_id = 208;

\qecho P06 ACTUAL RUN 3: Selective commercial product filter (one summary row)
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)
SELECT COALESCE(SUM(item_count),0) AS total_order_items,
       SUM(quantity) AS total_quantity,
       SUM(recorded_line_sales) AS total_recorded_line_sales,
       SUM(recorded_item_profit) AS total_recorded_item_profit
FROM mart.vw_commercial_item_base
WHERE product_id = 208;
\qecho STEP 5.6A PERFORMANCE BASELINE COMPLETE (review plans before tuning)
ROLLBACK;
