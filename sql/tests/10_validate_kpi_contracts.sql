-- ShipSense 360 | Phase 5.2C | KPI contract validation
-- Target: shipsense360, original validated snapshot (batch 173).
-- Read-only; synthetic records exist only inside CTEs.
-- Run with psql -v ON_ERROR_STOP=1. Any failed assertion raises an error.

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

DO $test$
DECLARE
    failures bigint;
    tested bigint;
    failed_names text;
    r record;
    group_count integer := 0;
    roll_orders bigint := 0;
    roll_eligible bigint := 0;
    roll_late bigint := 0;
    roll_on bigint := 0;
    roll_early bigint := 0;
    roll_cancelled bigint := 0;
    roll_actual numeric := 0;
    roll_scheduled numeric := 0;
    roll_diff numeric := 0;
    tolerance constant double precision := 0.0001;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;

    -- 1. Synthetic classification and aggregate tests.
    -- Expected outcomes are specified independently of the CASE expression.
    WITH fixtures(scenario, id, fact_key, lookup_key, label, cancelled,
                  late_flag, actual_days, scheduled_days, expected_status) AS (
        VALUES
        ('cancelled_only',1,4,4,'Shipping canceled',true,0,5,3,'CANCELLED'),
        ('cancelled_only',2,4,4,'Shipping canceled',true,0,3,3,'CANCELLED'),
        ('cancelled_only',3,4,4,'Shipping canceled',true,0,1,3,'CANCELLED'),
        ('no_late',4,2,2,'Shipping on time',false,0,3,3,'ELIGIBLE'),
        ('no_late',5,3,3,'Advance shipping',false,0,1,3,'ELIGIBLE'),
        ('mixed',6,1,1,'Late delivery',false,1,5,3,'ELIGIBLE'),
        ('mixed',7,2,2,'Shipping on time',false,0,3,3,'ELIGIBLE'),
        ('mixed',8,3,3,'Advance shipping',false,0,1,3,'ELIGIBLE'),
        ('mixed',9,4,4,'Shipping canceled',true,0,5,3,'CANCELLED'),
        ('mixed',10,0,0,'Unknown',true,0,3,3,'UNKNOWN'),
        ('mixed',11,2,2,'Shipping on time',false,1,3,3,'CONFLICT'),
        ('invalid_only',12,0,0,'Late delivery',false,1,5,3,'UNKNOWN'),
        ('invalid_only',13,8,NULL,NULL,false,0,3,3,'UNKNOWN'),
        ('invalid_only',14,8,8,NULL,false,0,3,3,'UNKNOWN'),
        ('invalid_only',15,8,8,'Other outcome',false,0,3,3,'UNKNOWN'),
        ('invalid_only',16,4,4,'Shipping canceled',false,0,3,3,'CONFLICT'),
        ('invalid_only',17,2,2,'Shipping on time',true,0,3,3,'CONFLICT'),
        ('invalid_only',18,1,1,'Late delivery',false,0,5,3,'CONFLICT'),
        ('invalid_only',19,1,1,'Late delivery',false,1,3,3,'CONFLICT'),
        ('invalid_only',20,3,3,'Advance shipping',false,0,4,3,'CONFLICT'),
        ('invalid_only',21,2,2,'Shipping on time',false,0,2,3,'CONFLICT')
    ), inputs AS (
        SELECT *, actual_days - scheduled_days AS diff FROM fixtures
    ), classified AS (
        SELECT *, CASE
            WHEN lookup_key IS NULL OR fact_key = 0 OR label IS NULL
                OR label NOT IN ('Late delivery','Advance shipping',
                                 'Shipping on time','Shipping canceled') THEN 'UNKNOWN'
            WHEN cancelled IS DISTINCT FROM (label = 'Shipping canceled')
                OR late_flag IS DISTINCT FROM
                    (CASE WHEN label = 'Late delivery' THEN 1 ELSE 0 END) THEN 'CONFLICT'
            WHEN cancelled THEN 'CANCELLED'
            WHEN NOT ((label = 'Late delivery' AND diff > 0)
                OR (label = 'Advance shipping' AND diff < 0)
                OR (label = 'Shipping on time' AND diff = 0)) THEN 'CONFLICT'
            ELSE 'ELIGIBLE'
        END AS status FROM inputs
    ), expected(scenario, orders, eligible, late, on_schedule, early,
                cancelled, consistent_cancelled, unknown, conflict,
                actual_sum, scheduled_sum, diff_sum,
                late_pct, cancel_pct, on_pct, early_pct,
                avg_actual, avg_scheduled, avg_diff) AS (
        VALUES
        ('empty',0,0,0,0,0,0,0,0,0,NULL::bigint,NULL::bigint,NULL::bigint,
            NULL::numeric,NULL::numeric,NULL::numeric,NULL::numeric,
            NULL::numeric,NULL::numeric,NULL::numeric),
        ('cancelled_only',3,0,0,0,0,3,3,0,0,NULL,NULL,NULL,
            NULL,100,NULL,NULL,NULL,NULL,NULL),
        ('no_late',2,2,0,1,1,0,0,0,0,4,6,-2,
            0,0,50,50,2,3,-1),
        ('mixed',6,3,1,1,1,2,1,1,1,9,9,0,
            33.3333,33.3333,33.3333,33.3333,3,3,0),
        ('invalid_only',10,0,0,0,0,1,0,4,6,NULL,NULL,NULL,
            NULL,10,NULL,NULL,NULL,NULL,NULL)
    ), aggregates AS (
        SELECT e.scenario,
            count(c.id) AS orders,
            count(*) FILTER (WHERE c.status='ELIGIBLE') AS eligible,
            count(*) FILTER (WHERE c.status='ELIGIBLE' AND c.label='Late delivery') AS late,
            count(*) FILTER (WHERE c.status='ELIGIBLE' AND c.label='Shipping on time') AS on_schedule,
            count(*) FILTER (WHERE c.status='ELIGIBLE' AND c.label='Advance shipping') AS early,
            count(*) FILTER (WHERE c.cancelled) AS cancelled,
            count(*) FILTER (WHERE c.status='CANCELLED') AS consistent_cancelled,
            count(*) FILTER (WHERE c.status='UNKNOWN') AS unknown,
            count(*) FILTER (WHERE c.status='CONFLICT') AS conflict,
            sum(c.actual_days::bigint) FILTER (WHERE c.status='ELIGIBLE') AS actual_sum,
            sum(c.scheduled_days::bigint) FILTER (WHERE c.status='ELIGIBLE') AS scheduled_sum,
            sum(c.diff::bigint) FILTER (WHERE c.status='ELIGIBLE') AS diff_sum
        FROM expected e LEFT JOIN classified c USING (scenario)
        GROUP BY e.scenario
    ), results AS (
        SELECT a.*,
            round(100.0 * late / nullif(eligible,0),4) AS late_pct,
            round(100.0 * cancelled / nullif(orders,0),4) AS cancel_pct,
            round(100.0 * on_schedule / nullif(eligible,0),4) AS on_pct,
            round(100.0 * early / nullif(eligible,0),4) AS early_pct,
            round(actual_sum / nullif(eligible,0),6) AS avg_actual,
            round(scheduled_sum / nullif(eligible,0),6) AS avg_scheduled,
            round(diff_sum / nullif(eligible,0),6) AS avg_diff
        FROM aggregates a
    ), assertions AS (
        SELECT 'classification:' || id AS test_name,
               status IS NOT DISTINCT FROM expected_status AS passed FROM classified
        UNION ALL
        SELECT 'aggregate:' || a.scenario,
            ROW(a.orders,a.eligible,a.late,a.on_schedule,a.early,a.cancelled,
                a.consistent_cancelled,a.unknown,a.conflict,a.actual_sum,a.scheduled_sum,a.diff_sum,
                a.late_pct,a.cancel_pct,a.on_pct,a.early_pct,a.avg_actual,a.avg_scheduled,a.avg_diff)
            IS NOT DISTINCT FROM
            ROW(e.orders,e.eligible,e.late,e.on_schedule,e.early,e.cancelled,
                e.consistent_cancelled,e.unknown,e.conflict,e.actual_sum,e.scheduled_sum,e.diff_sum,
                e.late_pct,e.cancel_pct,e.on_pct,e.early_pct,e.avg_actual,e.avg_scheduled,e.avg_diff)
            AND a.orders = a.eligible + a.consistent_cancelled + a.unknown + a.conflict
            AND a.eligible = a.late + a.on_schedule + a.early
            AND a.diff_sum IS NOT DISTINCT FROM (a.actual_sum - a.scheduled_sum)
        FROM results a JOIN expected e USING (scenario)
    )
    SELECT count(*), count(*) FILTER (WHERE passed IS NOT TRUE),
           string_agg(test_name, ', ' ORDER BY test_name) FILTER (WHERE passed IS NOT TRUE)
    INTO tested, failures, failed_names
    FROM assertions;
    IF tested <> 26 OR failures <> 0 THEN
        RAISE EXCEPTION 'Synthetic tests failed: %/%; %', failures, tested, failed_names;
    END IF;
    RAISE NOTICE 'PASS: 21 synthetic classifications and 5 population scenarios';

    -- 2. Filtered logistics: compare grouped CASE-based population with an
    -- independent direct-predicate query for every observed shipping mode.
    FOR r IN
        WITH classified AS (
            SELECT f.*, d.delivery_status_source AS label,
                CASE
                    WHEN d.fulfillment_outcome_key IS NULL OR f.fulfillment_outcome_key = 0
                        OR d.delivery_status_source IS NULL OR d.delivery_status_source NOT IN
                            ('Late delivery','Advance shipping','Shipping on time','Shipping canceled') THEN 'UNKNOWN'
                    WHEN f.is_shipping_cancelled IS DISTINCT FROM (d.delivery_status_source='Shipping canceled')
                        OR f.late_delivery_risk_source IS DISTINCT FROM
                            (CASE WHEN d.delivery_status_source='Late delivery' THEN 1 ELSE 0 END) THEN 'CONFLICT'
                    WHEN f.is_shipping_cancelled THEN 'CANCELLED'
                    WHEN NOT ((d.delivery_status_source='Late delivery' AND f.shipping_days_difference>0)
                        OR (d.delivery_status_source='Advance shipping' AND f.shipping_days_difference<0)
                        OR (d.delivery_status_source='Shipping on time' AND f.shipping_days_difference=0)) THEN 'CONFLICT'
                    ELSE 'ELIGIBLE'
                END AS status
            FROM warehouse.fact_order_fulfillment f
            LEFT JOIN warehouse.dim_fulfillment_outcome d USING (fulfillment_outcome_key)
        ), grouped AS (
            SELECT shipping_mode_key, count(*) AS orders,
                count(*) FILTER (WHERE status='ELIGIBLE') AS eligible,
                count(*) FILTER (WHERE status='ELIGIBLE' AND label='Late delivery') AS late,
                count(*) FILTER (WHERE status='ELIGIBLE' AND label='Shipping on time') AS on_schedule,
                count(*) FILTER (WHERE status='ELIGIBLE' AND label='Advance shipping') AS early,
                count(*) FILTER (WHERE is_shipping_cancelled) AS cancelled,
                sum(actual_shipping_calendar_days) FILTER (WHERE status='ELIGIBLE') AS actual_sum,
                sum(scheduled_shipping_days) FILTER (WHERE status='ELIGIBLE') AS scheduled_sum,
                sum(shipping_days_difference) FILTER (WHERE status='ELIGIBLE') AS diff_sum
            FROM classified GROUP BY shipping_mode_key
        )
        SELECT g.*, m.shipping_mode,
            round(100.0*g.late/nullif(g.eligible,0),4) AS late_pct,
            ROW(g.orders,g.eligible,g.late,g.on_schedule,g.early,g.cancelled,
                g.actual_sum,g.scheduled_sum,g.diff_sum) IS NOT DISTINCT FROM
            ROW(ref.orders,ref.eligible,ref.late,ref.on_schedule,ref.early,ref.cancelled,
                ref.actual_sum,ref.scheduled_sum,ref.diff_sum) AS matches
        FROM grouped g
        JOIN warehouse.dim_shipping_mode m USING (shipping_mode_key)
        CROSS JOIN LATERAL (
            SELECT count(*) AS orders,
                count(*) FILTER (WHERE is_eligible) AS eligible,
                count(*) FILTER (WHERE is_late) AS late,
                count(*) FILTER (WHERE is_on) AS on_schedule,
                count(*) FILTER (WHERE is_early) AS early,
                count(*) FILTER (WHERE is_shipping_cancelled) AS cancelled,
                sum(actual_shipping_calendar_days) FILTER (WHERE is_eligible) AS actual_sum,
                sum(scheduled_shipping_days) FILTER (WHERE is_eligible) AS scheduled_sum,
                sum(shipping_days_difference) FILTER (WHERE is_eligible) AS diff_sum
            FROM (
                SELECT p.*, (is_late OR is_on OR is_early) AS is_eligible
                FROM (
                    SELECT f.*,
                        (f.fulfillment_outcome_key<>0 AND NOT f.is_shipping_cancelled AND
                            d.delivery_status_source='Late delivery' AND f.late_delivery_risk_source=1
                            AND f.shipping_days_difference>0) AS is_late,
                        (f.fulfillment_outcome_key<>0 AND NOT f.is_shipping_cancelled AND
                            d.delivery_status_source='Shipping on time' AND f.late_delivery_risk_source=0
                            AND f.shipping_days_difference=0) AS is_on,
                        (f.fulfillment_outcome_key<>0 AND NOT f.is_shipping_cancelled AND
                            d.delivery_status_source='Advance shipping' AND f.late_delivery_risk_source=0
                            AND f.shipping_days_difference<0) AS is_early
                    FROM warehouse.fact_order_fulfillment f
                    LEFT JOIN warehouse.dim_fulfillment_outcome d USING (fulfillment_outcome_key)
                    WHERE f.shipping_mode_key=g.shipping_mode_key
                ) p
            ) q
        ) ref
        ORDER BY g.shipping_mode_key
    LOOP
        IF r.matches IS NOT TRUE OR r.orders <> r.eligible + r.cancelled
            OR r.eligible <> r.late + r.on_schedule + r.early
            OR r.diff_sum IS DISTINCT FROM (r.actual_sum-r.scheduled_sum) THEN
            RAISE EXCEPTION 'Filtered logistics mismatch: %', r.shipping_mode;
        END IF;
        group_count := group_count+1;
        roll_orders := roll_orders+r.orders;
        roll_eligible := roll_eligible+r.eligible;
        roll_late := roll_late+r.late;
        roll_on := roll_on+r.on_schedule;
        roll_early := roll_early+r.early;
        roll_cancelled := roll_cancelled+r.cancelled;
        roll_actual := roll_actual+coalesce(r.actual_sum,0);
        roll_scheduled := roll_scheduled+coalesce(r.scheduled_sum,0);
        roll_diff := roll_diff+coalesce(r.diff_sum,0);
        RAISE NOTICE 'PASS: logistics mode %; orders=%, eligible=%, late=%, late_pct=%',
            r.shipping_mode,r.orders,r.eligible,r.late,r.late_pct;
    END LOOP;
    IF group_count <> 4 OR ROW(roll_orders,roll_eligible,roll_late,roll_on,roll_early,
        roll_cancelled,roll_actual,roll_scheduled,roll_diff) IS DISTINCT FROM
        ROW(65752,62897,36048,11722,15127,2855,220235,184642,35593) THEN
        RAISE EXCEPTION 'Logistics rollup mismatch';
    END IF;
    IF round(100.0*roll_late/nullif(roll_eligible,0),4) IS DISTINCT FROM 57.3127::numeric
        OR round(100.0*roll_cancelled/nullif(roll_orders,0),4) IS DISTINCT FROM 4.3421::numeric
        OR round(100.0*roll_on/nullif(roll_eligible,0),4) IS DISTINCT FROM 18.6368::numeric
        OR round(100.0*roll_early/nullif(roll_eligible,0),4) IS DISTINCT FROM 24.0504::numeric
        OR round(roll_actual/nullif(roll_eligible,0),6) IS DISTINCT FROM 3.501518::numeric
        OR round(roll_scheduled/nullif(roll_eligible,0),6) IS DISTINCT FROM 2.935625::numeric
        OR round(roll_diff/nullif(roll_eligible,0),6) IS DISTINCT FROM 0.565893::numeric THEN
        RAISE EXCEPTION 'Weighted logistics KPI rollup mismatch';
    END IF;
    RAISE NOTICE 'PASS: all 4 logistics mode groups and weighted snapshot rollup';

    -- 3. Filtered commercial totals: group after a dimension join, then compare
    -- each mode with a direct fact-only filter and reconcile all additive totals.
    WITH grouped AS (
        SELECT m.shipping_mode_key, count(*) AS items, count(DISTINCT i.order_item_id) AS unique_items,
            sum(i.quantity) AS qty, sum(i.recorded_line_sales) AS sales,
            sum(i.recorded_discount_amount) AS discount, sum(i.recorded_net_amount) AS net,
            sum(i.recorded_item_profit) AS profit
        FROM warehouse.fact_order_item i
        JOIN warehouse.dim_shipping_mode m USING (shipping_mode_key)
        GROUP BY m.shipping_mode_key
    ), comparisons AS (
        SELECT g.*, (g.items=ref.items AND g.items=g.unique_items AND g.qty=ref.qty
            AND abs(g.sales-ref.sales)<=tolerance AND abs(g.discount-ref.discount)<=tolerance
            AND abs(g.net-ref.net)<=tolerance AND abs(g.profit-ref.profit)<=tolerance) AS matches
        FROM grouped g CROSS JOIN LATERAL (
            SELECT count(*) AS items, sum(quantity) AS qty,
                sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
                sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
            FROM warehouse.fact_order_item i WHERE i.shipping_mode_key=g.shipping_mode_key
        ) ref
    )
    SELECT count(*) AS groups, count(*) FILTER (WHERE matches IS NOT TRUE) AS failed,
           sum(items) AS items, sum(qty) AS qty, sum(sales) AS sales,
           sum(discount) AS discount, sum(net) AS net, sum(profit) AS profit
    INTO r FROM comparisons;
    IF (r.groups=4 AND r.failed=0 AND r.items=180519 AND r.qty=384079
        AND abs(r.sales-36784735.013379842)<=tolerance
        AND abs(r.discount-3730378.4025925691)<=tolerance
        AND abs(r.net-33054402.3802166134)<=tolerance
        AND abs(r.profit-3966902.974050357)<=tolerance) IS NOT TRUE THEN
        RAISE EXCEPTION 'Commercial mode or rollup mismatch';
    END IF;
    RAISE NOTICE 'PASS: all 4 commercial mode groups, item grain and financial rollup';

    -- 4. An empty commercial filter returns zero rows counted and NULL sums.
    SELECT count(*) AS items, sum(quantity) AS qty,
        sum(recorded_line_sales) AS sales, sum(recorded_discount_amount) AS discount,
        sum(recorded_net_amount) AS net, sum(recorded_item_profit) AS profit
    INTO r FROM warehouse.fact_order_item WHERE false;
    IF r.items<>0 OR r.qty IS NOT NULL OR r.sales IS NOT NULL OR r.discount IS NOT NULL
        OR r.net IS NOT NULL OR r.profit IS NOT NULL THEN
        RAISE EXCEPTION 'Empty commercial population contract mismatch';
    END IF;
    RAISE NOTICE 'PASS: empty commercial population (zero count, NULL sums)';
    RAISE NOTICE 'PHASE 5.2C KPI CONTRACT VALIDATION: PASS';
END;
$test$;

ROLLBACK;
