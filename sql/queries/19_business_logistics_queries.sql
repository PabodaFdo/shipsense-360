-- ShipSense 360 | V3.0 | Step 5.5A
-- Business SQL portfolio: logistics and shared-domain questions BQ-01 to BQ-06.
-- Initial snapshot: batch 173. All queries use order-date reporting.
-- Logistics: eligible non-cancelled orders for rates/durations; all orders
-- for volume/cancellations. Commercial: all recorded items; source units.
-- Run in psql with -v ON_ERROR_STOP=1. No persistent objects are changed.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Preflight: confirm inventory and safe one-to-one reporting joins.
DO $guard$
DECLARE
    g record;
    total_views bigint;
    logistics_views bigint;
    commercial_views bigint;
    l_count bigint;
    c_count bigint;
    l_unique bigint;
    c_unique bigint;
    unknown_keys bigint;
    differences bigint;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;
    SELECT COUNT(*),
           COUNT(*) FILTER (WHERE starts_with(viewname::text, 'vw_logistics_')),
           COUNT(*) FILTER (WHERE starts_with(viewname::text, 'vw_commercial_'))
    INTO total_views, logistics_views, commercial_views
    FROM pg_views WHERE schemaname = 'mart';
    IF ROW(total_views, logistics_views, commercial_views)
       IS DISTINCT FROM ROW(18::bigint, 8::bigint, 10::bigint) THEN
        RAISE EXCEPTION 'Unexpected mart inventory: total %, logistics %, commercial %',
            total_views, logistics_views, commercial_views;
    END IF;
    FOR g IN SELECT * FROM (VALUES
        ('monthly', 'order_month_start', 37),
        ('market', 'market', 5),
        ('region', 'market, order_region', 23),
        ('customer_segment', 'customer_segment_key, customer_segment', 3),
        ('shipping_mode', 'shipping_mode_key, shipping_mode', 4)
    ) AS t(suffix, key_columns, expected_groups)
    LOOP
        -- Only fixed, authored key lists are interpolated with %s.
        EXECUTE format($q$
            WITH l AS (SELECT jsonb_build_array(%1$s) AS k FROM mart.%2$I),
                 c AS (SELECT jsonb_build_array(%1$s) AS k FROM mart.%3$I),
                 diffs AS (
                     (SELECT k FROM l EXCEPT ALL SELECT k FROM c)
                     UNION ALL
                     (SELECT k FROM c EXCEPT ALL SELECT k FROM l)
                 )
            SELECT (SELECT COUNT(*) FROM l), (SELECT COUNT(*) FROM c),
                   (SELECT COUNT(DISTINCT k) FROM l),
                   (SELECT COUNT(DISTINCT k) FROM c),
                   (SELECT COUNT(*) FROM l WHERE k @> '[null]'::jsonb)
                     + (SELECT COUNT(*) FROM c WHERE k @> '[null]'::jsonb),
                   (SELECT COUNT(*) FROM diffs)
        $q$, g.key_columns, 'vw_logistics_kpi_' || g.suffix,
                            'vw_commercial_kpi_' || g.suffix)
        INTO l_count, c_count, l_unique, c_unique, unknown_keys, differences;
        IF l_count <> g.expected_groups OR c_count <> g.expected_groups
           OR l_unique <> l_count OR c_unique <> c_count
           OR unknown_keys <> 0 OR differences <> 0 THEN
            RAISE EXCEPTION 'Unsafe % join: rows %/%, unique %/%, null keys %, differences %',
                g.suffix, l_count, c_count, l_unique, c_unique, unknown_keys, differences;
        END IF;
        RAISE NOTICE 'PASS: % shared grain (% groups)', g.suffix, l_count;
    END LOOP;
END;
$guard$;

\qecho PREFLIGHT: Mart view inventory
SELECT COUNT(*) AS total_views,
       COUNT(*) FILTER (WHERE starts_with(viewname::text, 'vw_logistics_')) AS logistics_views,
       COUNT(*) FILTER (WHERE starts_with(viewname::text, 'vw_commercial_')) AS commercial_views
FROM pg_views WHERE schemaname = 'mart';

-- BQ-01: How do monthly order volumes and recorded sales change?
-- Grain: one observed order month; join independent summaries, not facts.
-- Boundary dates are not evidence of complete business coverage.
\qecho BQ-01: Monthly order volume and recorded commercial performance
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

-- BQ-02: Which shipping modes have the highest observed late rate?
-- Rank the unrounded ratio; zero denominator remains NULL and unranked.
\qecho BQ-02: Shipping-mode late-rate ranking
WITH rates AS (
    SELECT *, 100.0 * late_orders / NULLIF(eligible_orders, 0) AS exact_rate
    FROM mart.vw_logistics_kpi_shipping_mode
)
SELECT shipping_mode_key, shipping_mode, total_orders, eligible_orders,
       late_orders, cancelled_orders, unknown_outcome_orders, conflicting_outcome_orders,
       ROUND(exact_rate, 4) AS late_rate_pct,
       CASE WHEN exact_rate IS NOT NULL
            THEN RANK() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank
FROM rates
ORDER BY exact_rate DESC NULLS LAST, shipping_mode_key;

-- BQ-03: Which modes contribute the most eligible late orders?
-- Contribution denominator = all late orders; different from late rate.
\qecho BQ-03: Shipping-mode share of all observed late orders
SELECT shipping_mode_key, shipping_mode, eligible_orders, late_orders,
       late_fulfillment_rate_pct, unknown_outcome_orders, conflicting_outcome_orders,
       ROUND(100.0 * late_orders / NULLIF(SUM(late_orders) OVER (), 0), 4) AS late_order_share_pct,
       DENSE_RANK() OVER (ORDER BY late_orders DESC) AS late_volume_rank
FROM mart.vw_logistics_kpi_shipping_mode
ORDER BY late_orders DESC, shipping_mode_key;

-- BQ-04a: How do markets compare across the two business domains?
-- Grain: market. Commercial amounts include all recorded items.
\qecho BQ-04a: Market performance comparison
SELECT l.market, l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.cancellation_rate_pct,
       l.unknown_outcome_orders, l.conflicting_outcome_orders,
       c.total_order_items,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit
FROM mart.vw_logistics_kpi_market AS l
JOIN mart.vw_commercial_kpi_market AS c USING (market)
ORDER BY l.late_orders DESC, l.market;

-- BQ-04b: Which regions contribute the highest observed late volume?
-- Grain: market + region. Lower-quartile denominator is a descriptive
-- relative-volume caution, not an eligibility cutoff or an SLA target.
\qecho BQ-04b: Market-region performance and relative population caution
WITH regional AS (
    SELECT *, 100.0 * late_orders / NULLIF(eligible_orders, 0) AS exact_rate
    FROM mart.vw_logistics_kpi_region
), ranked AS (
    SELECT *, RANK() OVER (ORDER BY late_orders DESC) AS late_volume_rank,
           CASE WHEN exact_rate IS NOT NULL
                THEN RANK() OVER (ORDER BY exact_rate DESC NULLS LAST) END AS late_rate_rank
    FROM regional
), volume_reference AS (
    SELECT percentile_disc(0.25) WITHIN GROUP (ORDER BY eligible_orders) AS lower_quartile
    FROM regional WHERE eligible_orders > 0
)
SELECT r.market, r.order_region, r.total_orders, r.eligible_orders,
       r.late_orders, ROUND(r.exact_rate, 4) AS late_rate_pct,
       r.late_volume_rank, r.late_rate_rank, r.unknown_outcome_orders,
       r.conflicting_outcome_orders,
       v.lower_quartile AS relative_volume_reference,
       CASE WHEN r.eligible_orders = 0 THEN 'No eligible orders'
            WHEN r.eligible_orders <= v.lower_quartile THEN 'Lower-quartile population'
            ELSE 'Above lower quartile' END AS population_note,
       c.total_order_items,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit
FROM ranked AS r
CROSS JOIN volume_reference AS v
JOIN mart.vw_commercial_kpi_region AS c
    ON c.market = r.market AND c.order_region = r.order_region
ORDER BY r.late_volume_rank, r.market, r.order_region;

-- BQ-05: How do actual and scheduled shipping durations differ by mode?
-- Both averages use the same eligible population. Compare unrounded
-- signed difference to the overall reference using a scalar subquery.
\qecho BQ-05: Actual versus scheduled calendar-day shipping duration
WITH durations AS (
    SELECT *, total_shipping_days_difference / NULLIF(eligible_orders, 0) AS exact_difference
    FROM mart.vw_logistics_kpi_shipping_mode
)
SELECT shipping_mode_key, shipping_mode, eligible_orders,
       unknown_outcome_orders, conflicting_outcome_orders,
       avg_actual_shipping_days, avg_scheduled_shipping_days,
       avg_shipping_days_difference,
       CASE WHEN exact_difference IS NULL THEN 'No eligible orders'
            WHEN exact_difference > 0 THEN 'Above scheduled on average'
            WHEN exact_difference < 0 THEN 'Below scheduled on average'
            ELSE 'Equal to scheduled on average' END AS schedule_comparison,
       ROUND(exact_difference - (
           SELECT total_shipping_days_difference / NULLIF(eligible_orders, 0)
           FROM mart.vw_logistics_kpi_overall
       ), 6) AS difference_vs_overall_days
FROM durations
ORDER BY exact_difference DESC NULLS LAST, shipping_mode_key;

-- BQ-06: How does performance vary across customer segments?
-- Grain: segment key and label. Never join raw fact measures across grains.
\qecho BQ-06: Customer-segment commercial and logistics comparison
SELECT l.customer_segment_key, l.customer_segment,
       l.total_orders, l.eligible_orders, l.late_orders,
       l.late_fulfillment_rate_pct, l.cancellation_rate_pct,
       l.avg_shipping_days_difference, l.unknown_outcome_orders,
       l.conflicting_outcome_orders, c.total_order_items, c.total_quantity,
       ROUND(c.total_recorded_line_sales::numeric, 2) AS recorded_line_sales,
       ROUND(c.total_recorded_item_profit::numeric, 2) AS recorded_item_profit
FROM mart.vw_logistics_kpi_customer_segment AS l
JOIN mart.vw_commercial_kpi_customer_segment AS c
    USING (customer_segment_key, customer_segment)
ORDER BY l.total_orders DESC, l.customer_segment_key;

\qecho STEP 5.5A QUERY EXECUTION COMPLETE (interpretation pending review)
ROLLBACK;
