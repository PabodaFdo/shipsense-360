-- ShipSense 360 | V3.0 | Step 5.5B
-- Business questions BQ-07 to BQ-13 and BQ-01 composition diagnostic.
-- Snapshot: batch 173. Order-date basis. Commercial population: all recorded items.
-- Financial amounts are source units; no currency/accounting recognition assumed.
-- Run with psql -X -v ON_ERROR_STOP=1. No persistent database changes.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Check only dependencies needed for this script; do not rerun prior mart tests.
DO $guard$
DECLARE
    n bigint;
    n_unique bigint;
    n_null bigint;
    first_month date;
    last_month date;
    mismatches bigint;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
    SELECT count(*), count(DISTINCT order_month_start),
           count(*) FILTER (WHERE order_month_start IS NULL),
           min(order_month_start), max(order_month_start)
    INTO n, n_unique, n_null, first_month, last_month
    FROM mart.vw_commercial_kpi_monthly;
    IF ROW(n,n_unique,n_null,first_month,last_month) IS DISTINCT FROM
       ROW(37::bigint,37::bigint,0::bigint,DATE '2015-01-01',DATE '2018-01-01') THEN
        RAISE EXCEPTION 'Unexpected monthly coverage or duplicate keys';
    END IF;
    WITH expected AS (
        SELECT generate_series(DATE '2015-01-01'::timestamp,
                               DATE '2018-01-01'::timestamp,
                               INTERVAL '1 month')::date AS month_start
    ), differences AS (
        (SELECT month_start FROM expected EXCEPT ALL
         SELECT order_month_start FROM mart.vw_logistics_kpi_monthly)
        UNION ALL
        (SELECT order_month_start FROM mart.vw_logistics_kpi_monthly EXCEPT ALL
         SELECT month_start FROM expected)
        UNION ALL
        (SELECT month_start FROM expected EXCEPT ALL
         SELECT order_month_start FROM mart.vw_commercial_kpi_monthly)
        UNION ALL
        (SELECT order_month_start FROM mart.vw_commercial_kpi_monthly EXCEPT ALL
         SELECT month_start FROM expected)
    ) SELECT count(*) INTO mismatches FROM differences;
    IF mismatches <> 0 THEN RAISE EXCEPTION 'Monthly reporting keys mismatch'; END IF;
    IF (SELECT count(*) FROM mart.vw_commercial_kpi_category) <> 51
       OR (SELECT count(DISTINCT category_id) FROM mart.vw_commercial_kpi_category) <> 51
       OR (SELECT count(*) FROM mart.vw_commercial_kpi_product) <> 118
       OR (SELECT count(DISTINCT product_key) FROM mart.vw_commercial_kpi_product) <> 118
       OR (SELECT count(*) FROM mart.vw_logistics_kpi_region_mode) <> 92
       OR (SELECT count(DISTINCT ROW(market,order_region,shipping_mode_key))
           FROM mart.vw_logistics_kpi_region_mode) <> 92 THEN
        RAISE EXCEPTION 'Unexpected category/product/region-mode grain';
    END IF;
    RAISE NOTICE 'PASS: 37 matching consecutive months, 51 categories, 118 products, 92 region-mode groups';
END;
$guard$;

-- BQ-07: Rank all product categories by recorded line sales.
-- Grain: category ID and name. Rank unrounded stored aggregate values.
\qecho BQ-07: Category recorded-sales ranking
SELECT category_id, category_name, total_order_items, total_quantity,
       round(total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       round(total_recorded_item_profit::numeric, 2) AS recorded_item_profit,
       dense_rank() OVER (ORDER BY total_recorded_line_sales DESC NULLS LAST) AS sales_rank
FROM mart.vw_commercial_kpi_category
ORDER BY sales_rank, category_id;

-- BQ-08: Which products have negative total recorded item profit?
-- Subquery selects negative-total products; item counts distinguish negative
-- individual lines from negative product-level totals. Zero matches is valid.
\qecho BQ-08: Products with negative aggregate recorded item profit
WITH negative_products AS (
    SELECT * FROM mart.vw_commercial_kpi_product
    WHERE total_recorded_item_profit < 0
), item_profile AS (
    SELECT product_key, count(*) FILTER (WHERE recorded_item_profit < 0) AS negative_profit_items
    FROM mart.vw_commercial_item_base
    WHERE product_key IN (SELECT product_key FROM negative_products)
    GROUP BY product_key
)
SELECT p.product_id, p.product_name, p.category_id, p.category_name,
       p.total_order_items, i.negative_profit_items,
       round(p.total_recorded_line_sales::numeric,2) AS recorded_line_sales,
       round(p.total_recorded_item_profit::numeric,2) AS recorded_item_profit
FROM negative_products AS p
JOIN item_profile AS i USING (product_key)
ORDER BY p.total_recorded_item_profit, p.product_key;
\qecho BQ-08: Negative-product population summary (one row even if none)
SELECT count(*) AS observed_products,
       count(*) FILTER (WHERE total_recorded_item_profit < 0) AS negative_total_products,
       sum(total_order_items) FILTER (WHERE total_recorded_item_profit < 0) AS items_in_negative_total_products,
       round((sum(total_recorded_item_profit) FILTER (WHERE total_recorded_item_profit < 0))::numeric,2)
           AS recorded_profit_of_negative_total_products
FROM mart.vw_commercial_kpi_product;

-- BQ-09: Category contribution. Use unrounded aggregate components.
\qecho BQ-09: Category share of total recorded line sales
WITH components AS (
    SELECT category_id, category_name, total_recorded_line_sales AS sales,
           sum(total_recorded_line_sales) OVER () AS all_sales
    FROM mart.vw_commercial_kpi_category
)
SELECT category_id, category_name, round(sales::numeric,2) AS recorded_line_sales,
       round(all_sales::numeric,2) AS all_recorded_line_sales,
       round(100.0 * sales::numeric / nullif(all_sales::numeric,0),4) AS sales_share_pct
FROM components
ORDER BY sales DESC NULLS LAST, category_id;

-- BQ-10: Running total; cumulative from first observed month, not calendar YTD.
\qecho BQ-10: Cumulative recorded line sales over observed history
SELECT order_month_start,
       round(total_recorded_line_sales::numeric,2) AS recorded_line_sales,
       round((sum(total_recorded_line_sales) OVER (
           ORDER BY order_month_start ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ))::numeric,2) AS cumulative_recorded_line_sales,
       CASE WHEN order_month_start = DATE '2018-01-01' THEN 'Partial reporting year'
            ELSE 'Observed historical month' END AS coverage_note
FROM mart.vw_commercial_kpi_monthly
ORDER BY order_month_start;

-- BQ-11: MoM comparisons. LAG returns prior observed row; enforce calendar adjacency.
-- Late rate changes are percentage points, not relative percentage changes.
\qecho BQ-11: Month-over-month orders, sales and late-rate change
WITH monthly AS (
    SELECT l.order_month_start, l.total_orders,
           100.0*l.late_orders/nullif(l.eligible_orders,0) AS late_rate,
           c.total_recorded_line_sales::numeric AS sales
    FROM mart.vw_logistics_kpi_monthly l
    JOIN mart.vw_commercial_kpi_monthly c USING (order_month_start)
), lagged AS (
    SELECT *, lag(order_month_start) OVER w AS previous_month,
           lag(total_orders) OVER w AS previous_orders,
           lag(sales) OVER w AS previous_sales,
           lag(late_rate) OVER w AS previous_late_rate
    FROM monthly WINDOW w AS (ORDER BY order_month_start)
)
SELECT order_month_start, previous_month, total_orders, previous_orders,
       round(sales,2) AS recorded_line_sales, round(previous_sales,2) AS previous_sales,
       CASE WHEN previous_month = (order_month_start - INTERVAL '1 month')::date
            THEN round(100.0*(total_orders-previous_orders)/nullif(previous_orders,0),4) END AS orders_mom_pct,
       CASE WHEN previous_month = (order_month_start - INTERVAL '1 month')::date
            THEN round(100.0*(sales-previous_sales)/nullif(previous_sales,0),4) END AS sales_mom_pct,
       CASE WHEN previous_month = (order_month_start - INTERVAL '1 month')::date
            THEN round(late_rate-previous_late_rate,4) END AS late_rate_change_pp,
       CASE WHEN previous_month IS NULL THEN 'No prior observed month'
            WHEN previous_month <> (order_month_start - INTERVAL '1 month')::date THEN 'Calendar gap; comparison suppressed'
            WHEN order_month_start >= DATE '2017-10-01' THEN 'Order composition changed; review diagnostic'
            ELSE 'Adjacent observed months; completeness unverified' END AS comparison_note
FROM lagged ORDER BY order_month_start;

-- BQ-12: Same calendar month one year earlier, not previous observed 12th row.
-- No annual comparison is made for incomplete 2018. Different month lengths
-- and changing source/order composition are not adjusted by these ratios.
\qecho BQ-12: Year-over-year same-month orders, sales and late-rate change
WITH monthly AS (
    SELECT l.order_month_start, l.total_orders,
           100.0*l.late_orders/nullif(l.eligible_orders,0) AS late_rate,
           c.total_recorded_line_sales::numeric AS sales
    FROM mart.vw_logistics_kpi_monthly l
    JOIN mart.vw_commercial_kpi_monthly c USING (order_month_start)
)
SELECT cur.order_month_start, prev.order_month_start AS prior_year_month,
       cur.total_orders, prev.total_orders AS prior_year_orders,
       round(cur.sales,2) AS recorded_line_sales, round(prev.sales,2) AS prior_year_sales,
       round(100.0*(cur.total_orders-prev.total_orders)/nullif(prev.total_orders,0),4) AS orders_yoy_pct,
       round(100.0*(cur.sales-prev.sales)/nullif(prev.sales,0),4) AS sales_yoy_pct,
       round(cur.late_rate-prev.late_rate,4) AS late_rate_change_pp,
       CASE WHEN prev.order_month_start IS NULL THEN 'No prior-year month in snapshot'
            WHEN cur.order_month_start >= DATE '2017-10-01' THEN 'Order composition changed; review diagnostic'
            ELSE 'Same calendar month; completeness unverified' END AS comparison_note,
       CASE WHEN cur.order_month_start = DATE '2018-01-01' THEN '2018 is a partial reporting year'
            ELSE 'Observed historical month' END AS coverage_note
FROM monthly cur LEFT JOIN monthly prev
 ON prev.order_month_start = (cur.order_month_start - INTERVAL '1 year')::date
ORDER BY cur.order_month_start;

-- BQ-13: Historical operational review candidates, not approved priorities.
-- Separate volume and rate ranks, compare with the weighted overall rate,
-- flag lower-quartile eligible groups without excluding any observation.
\qecho BQ-13: Market-region-mode historical operational review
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

-- BQ-01 follow-up: investigate the observed late-2017 composition shift.
-- Aggregate item records to parent order + month first; then to month.
-- No order IDs are printed and no customer identifiers are retrieved.
\qecho BQ-01 follow-up: Monthly item and quantity composition per parent order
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

\qecho STEP 5.5B QUERY EXECUTION COMPLETE (review results and composition checks)
ROLLBACK;
