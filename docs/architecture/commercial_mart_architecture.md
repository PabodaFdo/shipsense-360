# ShipSense 360 — Commercial Intelligence Mart Architecture

## 1. Document control

| Attribute | Value |
|---|---|
| Project specification | V3.0 |
| Phase / step | 5 — SQL Analytics and Data Marts / 5.4 |
| Version | 1.0 |
| Review date | 2026-12-02 |
| Database | `shipsense360` (PostgreSQL 18.4) |
| Reference snapshot | Original validated DataCo snapshot; permanent ETL batch 173 |
| KPI contract | `docs/data_dictionary/business_kpi_dictionary.md` (v1.1) |
| Technical status | Deployed and validated (5.4A–C) |
| Validation evidence | `reports/sql_analytics/commercial_mart_validation.md` |

The Commercial Intelligence Mart supports descriptive and diagnostic reporting of recorded sales, quantity, discounts, net amounts and recorded item profit across product and business dimensions. It does not establish recognized accounting revenue, realized profit, source currency or causal relationships.

## 2. Layer architecture and grain

```mermaid
graph TD
    F[warehouse.fact_order_item] --> B[mart.vw_commercial_item_base]
    D[Seven dimensions / eight joins] --> B
    B --> O[vw_commercial_kpi_overall]
    B --> T[vw_commercial_kpi_monthly]
    B --> P[vw_commercial_kpi_product]
    B --> C[vw_commercial_kpi_category]
    B --> DE[vw_commercial_kpi_department]
    B --> S[vw_commercial_kpi_customer_segment]
    B --> M[vw_commercial_kpi_market]
    B --> R[vw_commercial_kpi_region]
    B --> SM[vw_commercial_kpi_shipping_mode]
```

All ten commercial objects are standard PostgreSQL views. The base view preserves one row per unique `order_item_id`, with unique `order_item_key`. Parent `order_id` can repeat across items. The base view reads the item fact directly; it does not join the order fulfillment fact or Logistics Mart. Each aggregate view reads the commercial base view directly. Views store definitions, not separate physical copies of results. Deployment changes only mart view definitions and comments.

### Source relationships

| Source dimension | Fact join key | Analytical role |
|---|---|---|
| `warehouse.dim_product` | `product_key` | Product, category and department identities and labels |
| `warehouse.dim_date` (od) | `order_date_key` | Order date, year, quarter, month and month start |
| `warehouse.dim_date` (sd) | `shipping_date_key` | Shipping date and month start |
| `warehouse.dim_shipping_mode` | `shipping_mode_key` | Service mode |
| `warehouse.dim_destination` | `destination_key` | Market, region, country, state and city |
| `warehouse.dim_customer_segment` | `customer_segment_key` | Customer segment |
| `warehouse.dim_fulfillment_outcome` | `fulfillment_outcome_key` | Original source outcome |
| `warehouse.dim_order_status` | `order_status_key` | Original source order status |

All eight joins are LEFT JOINs to dimension keys. Unique dimension keys and validated foreign keys constrain the expected cardinality; LEFT JOIN alone does not guarantee grain preservation. The validation script checks key coverage and projected values. Unknown dimension key 0 remains a reserved warehouse member; missing lookups would retain the item and expose NULL attributes rather than silently remove it. The two date joins are role-playing relationships. No customer identifier or order-level logistics count/duration measures are exposed.

## 3. View catalogue

All names are in schema `mart`. Row counts describe the validated snapshot and are not intrinsic properties of views.

| View | Grain / grouping columns | Observed rows |
|---|---|---:|
| `vw_commercial_item_base` | Unique `order_item_id` / `order_item_key` | 180519 |
| `vw_commercial_kpi_overall` | Single summary, no GROUP BY | 1 |
| `vw_commercial_kpi_monthly` | `order_month_start` | 37 |
| `vw_commercial_kpi_product` | `product_key`, `product_id`, `product_name`, `category_id`, `category_name`, `department_id`, `department_name` | 118 |
| `vw_commercial_kpi_category` | `category_id`, `category_name` | 51 |
| `vw_commercial_kpi_department` | `department_id`, `department_name` | 11 |
| `vw_commercial_kpi_customer_segment` | `customer_segment_key`, `customer_segment` | 3 |
| `vw_commercial_kpi_market` | `market` | 5 |
| `vw_commercial_kpi_region` | `market`, `order_region` | 23 |
| `vw_commercial_kpi_shipping_mode` | `shipping_mode_key`, `shipping_mode` | 4 |

The nine aggregate views return 253 rows in total across separate reporting grains. Do not combine those rows into a single additive fact or sum across overlapping summaries.

## 4. Base-view column contract

The base view projects 42 columns, grouped below by purpose.

| Purpose | Columns |
|---|---|
| Item and parent identifiers | `order_item_key`, `order_item_id`, `order_id` |
| Product hierarchy | `product_key`, `product_id`, `product_name`, `category_id`, `category_name`, `department_id`, `department_name` |
| Date roles | `order_date_key`, `shipping_date_key`, `order_date`, `shipping_date`, `order_month_start`, `shipping_month_start`, `order_year`, `order_quarter`, `order_month` |
| Shipping mode | `shipping_mode_key`, `shipping_mode` |
| Destination | `destination_key`, `market`, `order_region`, `order_country`, `order_state`, `order_city` |
| Customer segment | `customer_segment_key`, `customer_segment` |
| Outcome and status | `fulfillment_outcome_key`, `delivery_status_source`, `order_status_key`, `order_status_source` |
| Additive count and quantity | `item_count`, `quantity` |
| Recorded monetary measures | `recorded_line_sales`, `recorded_discount_amount`, `recorded_net_amount`, `recorded_item_profit` |
| Non-additive source measures | `recorded_unit_price`, `reported_discount_rate`, `reported_profit_ratio` |

`item_count` is the constant `1::smallint` per item. The original quantity and financial fields are projected unchanged. Month starts are derived from role-specific date dimension values, not from a month name alone.

## 5. Aggregate KPI contract

The six shared measures correspond to COM-01 through COM-06 in the KPI dictionary. The default population is all recorded items, including cancelled outcomes and negative recorded item-profit observations.

| Aggregate column | Expression | Empty ungrouped population |
|---|---|---|
| `total_order_items` | `COALESCE(SUM(item_count), 0)` | 0 |
| `total_quantity` | `SUM(quantity)` | NULL |
| `total_recorded_line_sales` | `SUM(recorded_line_sales)` | NULL |
| `total_recorded_discount_amount` | `SUM(recorded_discount_amount)` | NULL |
| `total_recorded_net_amount` | `SUM(recorded_net_amount)` | NULL |
| `total_recorded_item_profit` | `SUM(recorded_item_profit)` | NULL |

All six measures are additive across disjoint item populations. Grouped views emit observed groups only. Do not multiply recorded line sales by quantity or reconstruct amounts using source rates. Do not assume recorded sales minus recorded discounts always equals recorded net amount at row level. Historical source arithmetic inconsistencies were retained during profiling and ETL.

Unit prices and reported ratios are not additive and are not included in the aggregate views. Distinct parent order counts are not additive across product or category groups: one order may contain items in several groups. Currency and accounting recognition are unverified; amounts are expressed in source units. Preserve negative recorded profit and use full precision for reconciliation; display rounding is separate.

## 6. Reporting identities and date basis

- Group products by their stable identity and descriptive hierarchy, not by product name alone.
- Group categories by ID and label. IDs 13 and 37 both have the label Electronics and must remain distinct.
- Group departments by ID and label. Group regions within markets to retain geographic context.
- Use order date as the default reporting role. Shipping-date analysis must be separately labeled.
- The observed order-month coverage is January 2015 through January 2018 (37 months, no unknown month group). 2018 is not a full reporting year; observed date coverage does not independently establish source completeness.
- Do not treat `delivery_status_source` as a verified final customer receipt timestamp or apply order-level fulfillment eligibility to the default commercial totals.

## 7. Safe cross-mart usage

The Logistics Mart uses order grain; the Commercial Mart uses item grain. For combined monthly or market reporting, aggregate each domain independently to an equivalent shared reporting grain, then join the unique grouped results on the complete grouping key. Check key coverage and uniqueness first. Never sum order-level measures after a one-to-many order-item join. For product-filtered order counts, calculate distinct parent IDs with the specified population rather than summing product group counts.

## 8. Deployment and validation

Run from the repository root with PostgreSQL credentials entered locally. Creation scripts are transactional; tests use read-only repeatable-read transactions, assertions and rollback. Use `ON_ERROR_STOP=1` and inspect exit codes. The commands below document reproducibility, not a requirement to redeploy an already validated mart.

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/15_create_commercial_item_base.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/16_validate_commercial_item_base.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/17_create_commercial_kpi_views.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/18_validate_commercial_kpi_views.sql
```

Script 16 validates exact item coverage, projected values, global and filtered KPIs, category identity, retained cancelled/negative-profit items and empty input. Script 18 independently groups the warehouse and reconciles against each actual aggregate view using JSONB composite group keys and a FULL JOIN, checks group uniqueness and expected counts, and reconciles additive rollups. Counts and quantity use exact comparison; financial aggregates use an absolute tolerance of 0.0001 source units.

## 9. Limitations and next steps

The acceptance tests are specific to Batch 173. Future snapshots need updated baseline expectations and appropriate regression tests. Standard views were selected first; no additional indexes or materialized views were introduced. Query performance, combined cross-mart reconciliation, business query portfolio and BI reconciliation remain separate later tasks. This document records successful local execution evidence supplied by the developer; it is not an independent rerun. Step 5.4 technical implementation is complete; repository checkpoint verification follows.
