# ShipSense 360 — Logistics Performance Mart Architecture

## 1. Document control

| Attribute | Value |
|---|---|
| Project specification | V3.0 |
| Phase / step | 5 — SQL Analytics and Data Marts / 5.3 |
| Version | 1.0 |
| Review date | 2026-12-02 |
| Database | `shipsense360` (PostgreSQL 18.4) |
| Reference snapshot | Original validated DataCo snapshot; permanent ETL batch 173 |
| KPI contract | `docs/data_dictionary/business_kpi_dictionary.md` (v1.1) |
| Technical status | Deployed and validated (Steps 5.3A–C) |
| Validation evidence | `reports/sql_analytics/logistics_mart_validation.md` |

This subject-oriented analytical layer supports descriptive and diagnostic logistics reporting. It preserves order grain and provides consistent order volume, observed fulfillment, cancellation and calendar-day shipping duration measures. It does not estimate future delays, identify causal drivers or measure confirmed customer receipt.

## 2. Layer architecture and grain

```mermaid
graph TD
    F[warehouse.fact_order_fulfillment] --> B[mart.vw_logistics_order_base]
    D[Six conformed dimensions / seven joins] --> B
    B --> O[vw_logistics_kpi_overall]
    B --> S[vw_logistics_kpi_shipping_mode]
    B --> T[vw_logistics_kpi_monthly]
    B --> M[vw_logistics_kpi_market]
    B --> R[vw_logistics_kpi_region]
    B --> C[vw_logistics_kpi_customer_segment]
    B --> RM[vw_logistics_kpi_region_mode]
```

All eight objects are standard PostgreSQL views. The base view has exactly one row per unique order (`order_id`, with unique `order_key`). Each aggregate view reads the base view directly and represents a separate reporting grain. There is no item fact or product dimension join in this mart. The views store query definitions rather than a separate copy of result rows. Warehouse fact and dimension records remain unchanged by deployment.

### Source relationships

All seven dimension joins are LEFT JOINs from the order fact to unique dimension keys. The foreign keys and dimension primary keys were verified during Step 5.1. The two date joins implement role-playing date dimensions.

| Source dimension | Fact join key | Analytical role |
|---|---|---|
| `warehouse.dim_date` (od) | `order_date_key` | Order date, year, quarter, month and month-start |
| `warehouse.dim_date` (sd) | `shipping_date_key` | Shipping date and shipping month-start |
| `warehouse.dim_shipping_mode` | `shipping_mode_key` | Shipping service |
| `warehouse.dim_destination` | `destination_key` | Market, region, country, state, city |
| `warehouse.dim_customer_segment` | `customer_segment_key` | Customer segment |
| `warehouse.dim_fulfillment_outcome` | `fulfillment_outcome_key` | Original fulfillment outcome label |
| `warehouse.dim_order_status` | `order_status_key` | Original order status label |

Each fact row can match at most one member per join. LEFT JOINs retain the fact row when a lookup is missing; they do not by themselves guarantee grain preservation. Key uniqueness and row coverage are tested explicitly. The reserved unknown member is represented by key 0. No customer ID, product identifier or order-item identifier is projected by the base view.

## 3. View catalogue

All names below are in schema `mart`. Counts refer to the verified initial snapshot, not a fixed property of standard views.

| View | Grain / grouping keys | Observed rows |
|---|---|---:|
| `vw_logistics_order_base` | Unique `order_id` / `order_key` | 65752 |
| `vw_logistics_kpi_overall` | Single summary; no GROUP BY | 1 |
| `vw_logistics_kpi_shipping_mode` | `shipping_mode_key`, `shipping_mode` | 4 |
| `vw_logistics_kpi_monthly` | `order_month_start` | 37 |
| `vw_logistics_kpi_market` | `market` | 5 |
| `vw_logistics_kpi_region` | `market`, `order_region` | 23 |
| `vw_logistics_kpi_customer_segment` | `customer_segment_key`, `customer_segment` | 3 |
| `vw_logistics_kpi_region_mode` | `market`, `order_region`, `shipping_mode_key`, `shipping_mode` | 92 |

The overall view returns one row even when its input is empty. Grouped views return observed groups only. The monthly view has no calendar scaffold and retains a NULL date bucket if present. Grouping region with market avoids assuming globally unique region labels. The six grouped views and the overall view return 165 summary rows in total, across overlapping representations of the same orders; these rows must not be combined as independent observations.

## 4. Eligibility and KPI components

Classification follows the KPI dictionary in this precedence order:

1. UNKNOWN: missing outcome lookup, key 0, NULL or unrecognized outcome label.
2. CONFLICT: known label inconsistent with the source cancellation flag or source late indicator.
3. CANCELLED: consistent source cancellation.
4. CONFLICT: non-cancelled outcome inconsistent with the sign of actual-minus-scheduled shipping days.
5. ELIGIBLE: all remaining recognized, consistent non-cancelled orders.

For eligible orders, Late delivery requires a positive duration difference, Advance shipping a negative difference, and Shipping on time a zero difference. Cancelled orders are excluded from fulfillment rates and duration averages regardless of the sign of their duration difference.

The base view exposes the original `order_count`, eight derived count components (`eligible_order_count`, `late_order_count`, `on_schedule_order_count`, `early_order_count`, `cancelled_order_count`, `consistent_cancelled_order_count`, `unknown_outcome_order_count`, `conflicting_outcome_order_count`), and three eligible duration components (`eligible_actual_shipping_days`, `eligible_scheduled_shipping_days`, `eligible_shipping_days_difference`). Count components are 0 or 1. Eligible duration components are NULL outside the eligible population.

`cancelled_order_count` follows the source boolean flag and is independent of the exclusive classification. `consistent_cancelled_order_count` counts only the CANCELLED class. In a future snapshot the source cancellation flag could overlap UNKNOWN or CONFLICT. Therefore the exclusive partition uses consistent cancellations, not all cancellation flags.

## 5. Aggregate measure contract

Every aggregate view publishes the same 19 measure columns, plus its grouping columns.

| Type | Measures |
|---|---|
| Nine counts | `total_orders`, `eligible_orders`, `late_orders`, `on_schedule_orders`, `early_orders`, `cancelled_orders`, `consistent_cancelled_orders`, `unknown_outcome_orders`, `conflicting_outcome_orders` |
| Three duration sums | `total_actual_shipping_days`, `total_scheduled_shipping_days`, `total_shipping_days_difference` |
| Four rates | `late_fulfillment_rate_pct`, `cancellation_rate_pct`, `on_schedule_rate_pct`, `early_fulfillment_rate_pct` |
| Three averages | `avg_actual_shipping_days`, `avg_scheduled_shipping_days`, `avg_shipping_days_difference` |

- Counts are additive over disjoint groups and default to zero for empty aggregate input.
- Duration sums are additive over eligible observations; SUM returns NULL when no eligible observations exist. Do not replace excluded row-level durations with zero.
- Late, on-schedule and early rates use eligible orders as denominator. Cancellation rate uses all orders and the source cancellation count as numerator.
- Rates are percentages on the 0–100 scale, rounded to four decimal places. Duration averages use the eligible duration sum divided by eligible count, rounded to six decimals. `NULLIF` protects zero denominators.
- Recalculate rates and averages from additive components after applying filters or combining disjoint groups. Never sum percentages or take an unweighted average of subgroup rates. In BI, avoid applying percentage formatting to already scaled percentage values without converting to fractions.

Reconciliation identities:

```text
all orders = eligible + consistent cancelled + unknown + conflicting
eligible = late + on schedule + early
eligible duration difference sum = eligible actual sum - eligible scheduled sum
```

The last identity requires NULL-safe comparison for a population with no eligible orders.

## 6. Reporting usage

Default date basis is order date. Shipping-date analysis must be explicitly labelled. The order date coverage is 2015-01-01 through 2018-01-31; shipping date coverage is 2015-01-03 through 2018-02-06. There are 37 observed order months with no unknown month groups. The 2018 order year and February 2018 shipping month are incomplete reporting periods. Source timezone and final customer receipt are unverified.

Example: recompute the late rate over selected shipping-mode groups from their counts rather than displayed percentages:

```sql
SELECT SUM(eligible_orders) AS eligible_orders,
       SUM(late_orders) AS late_orders,
       ROUND(100.0 * SUM(late_orders)
           / NULLIF(SUM(eligible_orders), 0), 4) AS late_rate_pct
FROM mart.vw_logistics_kpi_shipping_mode
WHERE shipping_mode IN ('First Class', 'Second Class');
```

Use the base view when reporting requires a combination of filters not available in one aggregate view. Do not join different summary views as though they shared the same grain. For cross-domain analysis, aggregate order and item facts separately to compatible conformed dimensions before combining; product-filtered distinct-order metrics require an explicit population definition.

## 7. Deployment and acceptance

| Order | Repository script | Purpose |
|---:|---|---|
| 1 | `sql/marts/11_create_logistics_order_base.sql` | Create base view and comments |
| 2 | `sql/tests/12_validate_logistics_order_base.sql` | Direct row-level and KPI acceptance |
| 3 | `sql/marts/13_create_logistics_kpi_views.sql` | Create seven aggregate views and comments |
| 4 | `sql/tests/14_validate_logistics_kpi_views.sql` | Independent warehouse reconciliation and rollups |

Creation scripts use database guards and transactions with CREATE OR REPLACE VIEW. Validation scripts use read-only repeatable-read transactions and exception-based assertions. Run through psql with `ON_ERROR_STOP=1`; verify the process exit code and final PASS notice. The test scripts are acceptance tests for the original snapshot, not generic tests for arbitrary future loads.

All eight views were successfully deployed and accepted in the supplied PostgreSQL execution evidence. See the validation report for observed counts, measures and reproducibility commands.

## 8. Limitations and next steps

- The aggregate reference validator deliberately assumes no unknown/conflicting outcomes after explicitly verifying that premise. A future snapshot that violates it requires investigation and an updated reference strategy, not an automatic change to eligibility rules.
- Shipping performance measures are descriptive source classifications and calendar-day durations, not confirmed delivery SLA measurements. No verified business target or causal interpretation is assumed.
- Standard views were selected for simplicity and freshness; latency, execution plans, indexing and any materialization decision remain Step 5.6 work.
- Full cross-mart and representative downstream reconciliation remain Step 5.7 work. The current validation does not claim to test the future commercial mart or Power BI model.
- The next implementation task is Step 5.4 — Commercial Intelligence Mart, using item grain and recorded commercial values.
