
-- ============================================================
-- Project: ShipSense 360
-- Phase: 05 - SQL Analytics and Data Marts
-- Step: 5.2A - Business KPI Reference Baseline
-- File: sql/queries/09_kpi_reference_baseline.sql
--
-- Purpose:
-- Calculate reference business KPIs directly from the
-- validated warehouse before implementing analytical marts.
--
-- Target database: shipsense360
-- Execution mode: Read-only
-- ============================================================

BEGIN TRANSACTION
    ISOLATION LEVEL REPEATABLE READ
    READ ONLY;

-- Prevent execution against an unintended database.

DO $$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION
            'Incorrect database: %. Expected shipsense360.',
            current_database();
    END IF;
END;
$$;


-- ============================================================
-- 1. LOGISTICS KPI REFERENCE BASELINE
-- Grain: One row per unique order.
-- ============================================================

WITH order_population AS (

    SELECT
        f.order_id,
        f.is_shipping_cancelled,
        f.late_delivery_risk_source,
        f.actual_shipping_calendar_days,
        f.scheduled_shipping_days,
        f.shipping_days_difference,
        d.delivery_status_source,

        CASE

            -- Unknown or unrecognized fulfillment outcome.

            WHEN d.fulfillment_outcome_key IS NULL
                OR f.fulfillment_outcome_key = 0
                OR d.delivery_status_source IS NULL
                OR d.delivery_status_source NOT IN (
                    'Late delivery',
                    'Advance shipping',
                    'Shipping on time',
                    'Shipping canceled'
                )
            THEN 'UNKNOWN'

            -- Conflicting source outcome and indicators.

            WHEN f.is_shipping_cancelled IS DISTINCT FROM
                (d.delivery_status_source = 'Shipping canceled')

                OR f.late_delivery_risk_source
                    IS DISTINCT FROM
                    (
                        CASE
                            WHEN d.delivery_status_source =
                                'Late delivery'
                            THEN 1
                            ELSE 0
                        END
                    )
            THEN 'CONFLICT'

            -- Cancelled orders are not eligible.

            WHEN f.is_shipping_cancelled
            THEN 'CANCELLED'

            -- Check non-cancelled duration consistency.

            WHEN NOT (
                (
                    d.delivery_status_source = 'Late delivery'
                    AND f.shipping_days_difference > 0
                )
                OR (
                    d.delivery_status_source = 'Advance shipping'
                    AND f.shipping_days_difference < 0
                )
                OR (
                    d.delivery_status_source = 'Shipping on time'
                    AND f.shipping_days_difference = 0
                )
            )
            THEN 'CONFLICT'

            ELSE 'ELIGIBLE'

        END AS eligibility_status

    FROM warehouse.fact_order_fulfillment AS f

    LEFT JOIN warehouse.dim_fulfillment_outcome AS d
        ON f.fulfillment_outcome_key =
           d.fulfillment_outcome_key

),

logistics_metrics AS (

    SELECT

        COUNT(*) AS total_orders,

        COUNT(DISTINCT order_id) AS unique_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
        ) AS eligible_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
                AND delivery_status_source = 'Late delivery'
        ) AS late_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
                AND delivery_status_source = 'Shipping on time'
        ) AS on_schedule_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
                AND delivery_status_source = 'Advance shipping'
        ) AS early_orders,

        COUNT(*) FILTER (
            WHERE is_shipping_cancelled
        ) AS cancelled_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'CANCELLED'
        ) AS consistent_cancelled_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'UNKNOWN'
        ) AS unknown_outcome_orders,

        COUNT(*) FILTER (
            WHERE eligibility_status = 'CONFLICT'
        ) AS conflicting_outcome_orders,

        SUM(actual_shipping_calendar_days) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
        ) AS total_actual_shipping_days,

        SUM(scheduled_shipping_days) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
        ) AS total_scheduled_shipping_days,

        SUM(shipping_days_difference) FILTER (
            WHERE eligibility_status = 'ELIGIBLE'
        ) AS total_shipping_days_difference

    FROM order_population

)

SELECT

    total_orders,
    unique_orders,
    eligible_orders,
    late_orders,
    on_schedule_orders,
    early_orders,
    cancelled_orders,
    consistent_cancelled_orders,
    unknown_outcome_orders,
    conflicting_outcome_orders,

    ROUND(
        100.0 * late_orders
        / NULLIF(eligible_orders, 0),
        4
    ) AS late_fulfillment_rate_pct,

    ROUND(
        100.0 * cancelled_orders
        / NULLIF(total_orders, 0),
        4
    ) AS cancellation_rate_pct,

    ROUND(
        100.0 * on_schedule_orders
        / NULLIF(eligible_orders, 0),
        4
    ) AS on_schedule_rate_pct,

    ROUND(
        100.0 * early_orders
        / NULLIF(eligible_orders, 0),
        4
    ) AS early_fulfillment_rate_pct,

    total_actual_shipping_days,
    total_scheduled_shipping_days,
    total_shipping_days_difference,

    ROUND(
        total_actual_shipping_days
        / NULLIF(eligible_orders, 0),
        6
    ) AS avg_actual_shipping_days,

    ROUND(
        total_scheduled_shipping_days
        / NULLIF(eligible_orders, 0),
        6
    ) AS avg_scheduled_shipping_days,

    ROUND(
        total_shipping_days_difference
        / NULLIF(eligible_orders, 0),
        6
    ) AS avg_shipping_days_difference,

    CASE
        WHEN total_orders = unique_orders
        THEN 'PASS'
        ELSE 'FAIL'
    END AS order_grain_check,

    CASE
        WHEN total_orders =
            eligible_orders
            + consistent_cancelled_orders
            + unknown_outcome_orders
            + conflicting_outcome_orders
        THEN 'PASS'
        ELSE 'FAIL'
    END AS population_partition_check,

    CASE
        WHEN eligible_orders =
            late_orders
            + on_schedule_orders
            + early_orders
        THEN 'PASS'
        ELSE 'FAIL'
    END AS eligible_outcome_check,

    CASE
        WHEN total_shipping_days_difference
            IS NOT DISTINCT FROM (
                total_actual_shipping_days
                - total_scheduled_shipping_days
            )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS duration_reconciliation_check

FROM logistics_metrics;


-- ============================================================
-- 2. COMMERCIAL KPI REFERENCE BASELINE
-- Grain: One row per unique order item.
--
-- Includes all recorded order items.
-- No accounting recognition or currency is assumed.
-- ============================================================

WITH commercial_metrics AS (

    SELECT

        COUNT(*) AS total_order_items,

        COUNT(DISTINCT order_item_id)
            AS unique_order_items,

        SUM(quantity)
            AS total_quantity,

        SUM(recorded_line_sales)
            AS total_recorded_line_sales,

        SUM(recorded_discount_amount)
            AS total_recorded_discount_amount,

        SUM(recorded_net_amount)
            AS total_recorded_net_amount,

        SUM(recorded_item_profit)
            AS total_recorded_item_profit

    FROM warehouse.fact_order_item

)

SELECT

    total_order_items,
    unique_order_items,
    total_quantity,
    total_recorded_line_sales,
    total_recorded_discount_amount,
    total_recorded_net_amount,
    total_recorded_item_profit,

    CASE
        WHEN total_order_items = unique_order_items
        THEN 'PASS'
        ELSE 'FAIL'
    END AS item_grain_check,

    CASE
        WHEN total_quantity = 384079
        THEN 'PASS'
        ELSE 'FAIL'
    END AS quantity_baseline_check,

    CASE
        WHEN ABS(
            total_recorded_line_sales
            - 36784735.013379842
        ) <= 0.0001
        THEN 'PASS'
        ELSE 'FAIL'
    END AS recorded_sales_check,

    CASE
        WHEN ABS(
            total_recorded_discount_amount
            - 3730378.4025925691
        ) <= 0.0001
        THEN 'PASS'
        ELSE 'FAIL'
    END AS recorded_discount_check,

    CASE
        WHEN ABS(
            total_recorded_net_amount
            - 33054402.3802166134
        ) <= 0.0001
        THEN 'PASS'
        ELSE 'FAIL'
    END AS recorded_net_amount_check,

    CASE
        WHEN ABS(
            total_recorded_item_profit
            - 3966902.974050357
        ) <= 0.0001
        THEN 'PASS'
        ELSE 'FAIL'
    END AS recorded_item_profit_check

FROM commercial_metrics;


-- ============================================================
-- End read-only inspection transaction.
-- ============================================================

ROLLBACK;
