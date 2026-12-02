-- ShipSense 360 | Phase 5.3A | Direct logistics base-view acceptance
-- Snapshot-specific (permanent batch 173); read-only. No synthetic inserts.
-- Run with psql -v ON_ERROR_STOP=1; a failed assertion raises an exception.

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

DO $test$
DECLARE
    r record;
    n bigint;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database: %', current_database();
    END IF;

    -- 1. Object type and privacy-aware projection.
    IF NOT EXISTS (
        SELECT 1 FROM pg_class c JOIN pg_namespace s ON s.oid = c.relnamespace
        WHERE s.nspname = 'mart' AND c.relname = 'vw_logistics_order_base' AND c.relkind = 'v'
    ) THEN
        RAISE EXCEPTION 'Expected a standard logistics view';
    END IF;
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'mart' AND table_name = 'vw_logistics_order_base'
          AND column_name IN ('customer_id', 'order_item_id', 'order_item_key', 'product_key')
    ) THEN
        RAISE EXCEPTION 'Unexpected customer or item-grain column';
    END IF;
    RAISE NOTICE 'PASS: standard view and excluded customer/item identifiers';

    -- 2. Grain, uniqueness and complete business-key coverage.
    SELECT count(*) AS rows, count(DISTINCT order_id) AS orders,
           count(DISTINCT order_key) AS keys
    INTO r FROM mart.vw_logistics_order_base;
    IF r.rows <> 65752 OR r.orders <> r.rows OR r.keys <> r.rows THEN
        RAISE EXCEPTION 'Logistics grain mismatch: %', r;
    END IF;
    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment f
        FULL JOIN mart.vw_logistics_order_base v ON v.order_id = f.order_id
        WHERE f.order_id IS NULL OR v.order_id IS NULL
    ) THEN
        RAISE EXCEPTION 'Missing or unexpected order IDs in view';
    END IF;
    RAISE NOTICE 'PASS: % rows, unique order IDs and keys, exact order coverage', r.rows;

    -- 3. Check the actual view projection row by row against source facts
    -- and dimensions. All seven dimension references are known in this snapshot.
    SELECT count(*) INTO n
    FROM warehouse.fact_order_fulfillment f
    JOIN mart.vw_logistics_order_base v ON v.order_id = f.order_id
    JOIN warehouse.dim_date od ON od.date_key = f.order_date_key
    JOIN warehouse.dim_date sd ON sd.date_key = f.shipping_date_key
    JOIN warehouse.dim_shipping_mode sm ON sm.shipping_mode_key = f.shipping_mode_key
    JOIN warehouse.dim_destination d ON d.destination_key = f.destination_key
    JOIN warehouse.dim_customer_segment cs ON cs.customer_segment_key = f.customer_segment_key
    JOIN warehouse.dim_fulfillment_outcome fo ON fo.fulfillment_outcome_key = f.fulfillment_outcome_key
    JOIN warehouse.dim_order_status os ON os.order_status_key = f.order_status_key
    WHERE ROW(v.order_key, v.order_date_key, v.shipping_date_key,
              v.order_date, v.shipping_date, v.order_month_start, v.shipping_month_start,
              v.order_year, v.order_quarter, v.order_month,
              v.shipping_mode_key, v.shipping_mode, v.destination_key,
              v.market, v.order_region, v.order_country, v.order_state, v.order_city,
              v.customer_segment_key, v.customer_segment, v.fulfillment_outcome_key,
              v.delivery_status_source, v.order_status_key, v.order_status_source,
              v.order_count, v.actual_shipping_calendar_days, v.scheduled_shipping_days,
              v.shipping_days_difference, v.late_delivery_risk_source, v.is_shipping_cancelled)
          IS NOT DISTINCT FROM
          ROW(f.order_key, f.order_date_key, f.shipping_date_key,
              od.full_date, sd.full_date,
              od.full_date - (od.day_of_month::integer - 1),
              sd.full_date - (sd.day_of_month::integer - 1),
              od.calendar_year, od.calendar_quarter, od.calendar_month,
              f.shipping_mode_key, sm.shipping_mode, f.destination_key,
              d.market, d.order_region, d.order_country, d.order_state, d.order_city,
              f.customer_segment_key, cs.customer_segment, f.fulfillment_outcome_key,
              fo.delivery_status_source, f.order_status_key, os.order_status_source,
              f.order_count, f.actual_shipping_calendar_days, f.scheduled_shipping_days,
              f.shipping_days_difference, f.late_delivery_risk_source, f.is_shipping_cancelled);
    IF n <> 65752 THEN
        RAISE EXCEPTION 'Exact source projection mismatch: % matching orders', n;
    END IF;
    RAISE NOTICE 'PASS: exact fact and dimension projection for % orders', n;

    -- 4. In the verified snapshot, the source labels are consistent with
    -- indicators and duration sign. Compare every actual view component with
    -- independently derived reference values, not another copy of its CASE.
    IF EXISTS (
        SELECT 1 FROM mart.vw_logistics_order_base v
        JOIN warehouse.fact_order_fulfillment f ON f.order_id = v.order_id
        JOIN warehouse.dim_fulfillment_outcome fo ON fo.fulfillment_outcome_key = f.fulfillment_outcome_key
        WHERE ROW(v.eligibility_status, v.eligible_order_count, v.late_order_count,
                  v.on_schedule_order_count, v.early_order_count, v.cancelled_order_count,
                  v.consistent_cancelled_order_count, v.unknown_outcome_order_count,
                  v.conflicting_outcome_order_count, v.eligible_actual_shipping_days,
                  v.eligible_scheduled_shipping_days, v.eligible_shipping_days_difference)
              IS DISTINCT FROM
              ROW(CASE WHEN f.is_shipping_cancelled THEN 'CANCELLED' ELSE 'ELIGIBLE' END,
                  (NOT f.is_shipping_cancelled)::integer,
                  (fo.delivery_status_source = 'Late delivery')::integer,
                  (fo.delivery_status_source = 'Shipping on time')::integer,
                  (fo.delivery_status_source = 'Advance shipping')::integer,
                  f.is_shipping_cancelled::integer, f.is_shipping_cancelled::integer,
                  0, 0,
                  CASE WHEN NOT f.is_shipping_cancelled THEN f.actual_shipping_calendar_days END,
                  CASE WHEN NOT f.is_shipping_cancelled THEN f.scheduled_shipping_days END,
                  CASE WHEN NOT f.is_shipping_cancelled THEN f.shipping_days_difference END)
    ) THEN
        RAISE EXCEPTION 'Row-level eligibility or KPI component mismatch';
    END IF;
    RAISE NOTICE 'PASS: row-level eligibility and all KPI components';

    -- 5. Reconcile global totals against the committed Step 5.2 baseline.
    SELECT sum(order_count) AS orders, sum(eligible_order_count) AS eligible,
           sum(late_order_count) AS late, sum(on_schedule_order_count) AS on_schedule,
           sum(early_order_count) AS early, sum(cancelled_order_count) AS cancelled,
           sum(consistent_cancelled_order_count) AS consistent_cancelled,
           sum(unknown_outcome_order_count) AS unknown_n,
           sum(conflicting_outcome_order_count) AS conflict_n,
           sum(eligible_actual_shipping_days) AS actual_days,
           sum(eligible_scheduled_shipping_days) AS scheduled_days,
           sum(eligible_shipping_days_difference) AS diff_days
    INTO r FROM mart.vw_logistics_order_base;
    IF ROW(r.orders,r.eligible,r.late,r.on_schedule,r.early,r.cancelled,
           r.consistent_cancelled,r.unknown_n,r.conflict_n,r.actual_days,r.scheduled_days,r.diff_days)
       IS DISTINCT FROM ROW(65752,62897,36048,11722,15127,2855,2855,0,0,220235,184642,35593) THEN
        RAISE EXCEPTION 'Global baseline mismatch: %', r;
    END IF;
    IF r.orders <> r.eligible + r.consistent_cancelled + r.unknown_n + r.conflict_n
       OR r.eligible <> r.late + r.on_schedule + r.early
       OR r.diff_days <> r.actual_days - r.scheduled_days THEN
        RAISE EXCEPTION 'Population or duration identity mismatch';
    END IF;
    RAISE NOTICE 'PASS: global counts, exclusive partitions and duration sums';

    -- 6. Compare four filtered shipping-mode results with recorded Step 5.2C evidence.
    IF EXISTS (
        WITH expected(shipping_mode, orders, eligible, late) AS (
            VALUES ('First Class',10079,9602,9602), ('Same Day',3571,3407,1648),
                   ('Second Class',12778,12256,9803), ('Standard Class',39324,37632,14995)
        ), observed AS (
            SELECT shipping_mode, sum(order_count) AS orders,
                   sum(eligible_order_count) AS eligible, sum(late_order_count) AS late
            FROM mart.vw_logistics_order_base GROUP BY shipping_mode
        )
        SELECT 1 FROM expected e FULL JOIN observed o USING (shipping_mode)
        WHERE e.shipping_mode IS NULL OR o.shipping_mode IS NULL
           OR ROW(e.orders,e.eligible,e.late) IS DISTINCT FROM ROW(o.orders,o.eligible,o.late)
    ) THEN
        RAISE EXCEPTION 'Shipping-mode baseline mismatch';
    END IF;
    RAISE NOTICE 'PASS: all four shipping-mode populations and late counts';

    -- 7. Actual cancelled-only view filter: zero eligible counts, NULL sums/rates.
    SELECT count(*) AS orders, sum(eligible_order_count) AS eligible,
           sum(late_order_count) AS late,
           count(*) FILTER (WHERE shipping_days_difference > 0) AS positive_diff,
           sum(eligible_actual_shipping_days) AS actual_days,
           sum(eligible_scheduled_shipping_days) AS scheduled_days,
           sum(eligible_shipping_days_difference) AS diff_days,
           100.0 * sum(late_order_count) / nullif(sum(eligible_order_count),0) AS late_pct
    INTO r FROM mart.vw_logistics_order_base WHERE is_shipping_cancelled;
    IF ROW(r.orders,r.eligible,r.late,r.positive_diff)
       IS DISTINCT FROM ROW(2855,0,0,1650)
       OR r.actual_days IS NOT NULL OR r.scheduled_days IS NOT NULL
       OR r.diff_days IS NOT NULL OR r.late_pct IS NOT NULL THEN
        RAISE EXCEPTION 'Cancelled-only filter contract mismatch: %', r;
    END IF;
    RAISE NOTICE 'PASS: cancelled-only filter, including 1650 positive-duration cancellations';

    -- 8. Actual empty view filter: normalize empty count sums only.
    SELECT count(*) AS orders, coalesce(sum(eligible_order_count),0) AS eligible,
           sum(eligible_actual_shipping_days) AS actual_days,
           sum(eligible_scheduled_shipping_days) AS scheduled_days,
           sum(eligible_shipping_days_difference) AS diff_days,
           100.0 * coalesce(sum(late_order_count),0) /
               nullif(coalesce(sum(eligible_order_count),0),0) AS late_pct
    INTO r FROM mart.vw_logistics_order_base WHERE false;
    IF r.orders <> 0 OR r.eligible <> 0 OR r.actual_days IS NOT NULL
       OR r.scheduled_days IS NOT NULL OR r.diff_days IS NOT NULL OR r.late_pct IS NOT NULL THEN
        RAISE EXCEPTION 'Empty view filter contract mismatch: %', r;
    END IF;
    RAISE NOTICE 'PASS: empty filter, zero counts and NULL duration sums/rate';

    RAISE NOTICE 'PHASE 5.3A LOGISTICS BASE VIEW VALIDATION: PASS';
END;
$test$;

-- Compact global evidence from the actual deployed view.
SELECT count(*) AS view_rows,
       count(DISTINCT order_id) AS unique_orders,
       sum(eligible_order_count) AS eligible_orders,
       sum(late_order_count) AS late_orders,
       sum(cancelled_order_count) AS cancelled_orders,
       sum(unknown_outcome_order_count) AS unknown_orders,
       sum(conflicting_outcome_order_count) AS conflicting_orders,
       round(100.0 * sum(late_order_count) / nullif(sum(eligible_order_count),0),4) AS late_rate_pct,
       round(100.0 * sum(cancelled_order_count) / nullif(count(*),0),4) AS cancellation_rate_pct,
       round(sum(eligible_actual_shipping_days) / nullif(sum(eligible_order_count),0),6) AS avg_actual_days,
       round(sum(eligible_scheduled_shipping_days) / nullif(sum(eligible_order_count),0),6) AS avg_scheduled_days,
       round(sum(eligible_shipping_days_difference) / nullif(sum(eligible_order_count),0),6) AS avg_difference_days
FROM mart.vw_logistics_order_base;

ROLLBACK;
