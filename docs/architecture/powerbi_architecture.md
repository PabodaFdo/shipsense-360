# ShipSense 360 — Power BI Architecture

**Specification:** V3.0 | **Milestone:** 7.1 | **Design date:** 2026-12-05

**Status:** Source architecture assessed and design selected; Power BI implementation and reconciliation pending. Reference warehouse: `shipsense360`, PostgreSQL 18.4, committed ETL batch 173. Phase 6 checkpoint: `4ba9043`.

## 1. Scope and architectural decisions

Build four interactive report pages: Executive Overview, Shipping Performance, Commercial Intelligence and Geographic Analysis. Reuse validated PostgreSQL analytical sources and Phase 5 KPI contracts; use Phase 6 EDA as evidence for report design. No warehouse rebuild, predictive modelling, forecasting or new application deployment is required.

Use Import mode with narrow projections from the two existing mart base views and seven warehouse dimensions. The historical snapshot has no real-time requirement, and the two facts contain 246,271 rows. Import performance remains to be measured on the 8 GB laptop (last reported available memory: 2.2 GB). Use PBIP for reviewable project definitions if supported by the installed Desktop save options; do not commit binary reports or local data caches. Power BI connectivity and dedicated least-privilege access are Phase 7.2 deliverables, not completed features.

```mermaid
flowchart TD
    W[Validated PostgreSQL warehouse] --> L[Logistics base view]
    W --> C[Commercial base view]
    W --> D[Seven warehouse dimensions]
    L --> P[Power Query selective projections]
    C --> P
    D --> P
    P --> M[Import fact constellation semantic model]
    M --> K[Explicit DAX measures]
    K --> R[Four report pages]
    S[Existing SQL references and EDA findings] -. Reconciliation and design .-> K
```

## 2. Model table inventory

| Semantic table | Source | Grain | Expected rows |
|---|---|---|---:|
| FactOrderFulfillment | `mart.vw_logistics_order_base` | Order | 65,752 |
| FactOrderItem | `mart.vw_commercial_item_base` | Order item | 180,519 |
| DimDate | `warehouse.dim_date` plus BI calendar extension | Calendar day | 1,461 |
| DimDestination | `warehouse.dim_destination` | Destination key | 3,773 |
| DimProduct | `warehouse.dim_product` | Product key | 119 |
| DimShippingMode | `warehouse.dim_shipping_mode` | Shipping mode key | 5 |
| DimCustomerSegment | `warehouse.dim_customer_segment` | Segment key | 4 |
| DimFulfillmentOutcome | `warehouse.dim_fulfillment_outcome` | Outcome key | 5 |
| DimOrderStatus | `warehouse.dim_order_status` | Status key | 10 |
| **Total** | **9 source-backed tables** | | **251,648** |

Counts are expectations for the original snapshot, not observed Power BI import counts. Auxiliary disconnected selector or measure tables, if introduced, are excluded. Do not import the other 16 aggregate mart views by default; retain them as independent SQL reference sources.

## 3. Explicit source projections

### FactOrderFulfillment (20 of 43 columns)

| Column | Model type | Purpose |
|---|---|---|
| `order_id` | Whole Number | Hidden parent membership key |
| `order_date` | Date | Default date relationship |
| `shipping_date` | Date | Alternative date relationship |
| `shipping_mode_key` | Whole Number | Dimension relationship |
| `destination_key` | Whole Number | Dimension relationship |
| `customer_segment_key` | Whole Number | Dimension relationship |
| `fulfillment_outcome_key` | Whole Number | Dimension relationship |
| `order_status_key` | Whole Number | Dimension relationship |
| `order_count` | Whole Number | Total order component |
| `eligible_order_count` | Whole Number | Eligible population |
| `late_order_count` | Whole Number | Eligible late count |
| `on_schedule_order_count` | Whole Number | Eligible on-schedule count |
| `early_order_count` | Whole Number | Eligible early count |
| `cancelled_order_count` | Whole Number | Independent cancellation count |
| `consistent_cancelled_order_count` | Whole Number | Exclusive cancellation classification |
| `unknown_outcome_order_count` | Whole Number | Unknown classification |
| `conflicting_outcome_order_count` | Whole Number | Conflicting classification |
| `eligible_actual_shipping_days` | Whole Number | Eligible duration numerator |
| `eligible_scheduled_shipping_days` | Whole Number | Eligible scheduled numerator |
| `eligible_shipping_days_difference` | Whole Number | Signed difference and delay severity |

Preserve NULL in eligible duration components for ineligible orders. Reuse SQL classification components rather than reimplementing eligibility in DAX.

### FactOrderItem (16 of 42 columns)

| Column | Model type | Purpose |
|---|---|---|
| `order_id` | Whole Number | Hidden parent membership key |
| `product_key` | Whole Number | Product relationship |
| `order_date` | Date | Default date relationship |
| `shipping_date` | Date | Alternative date relationship |
| `shipping_mode_key` | Whole Number | Dimension relationship |
| `destination_key` | Whole Number | Dimension relationship |
| `customer_segment_key` | Whole Number | Dimension relationship |
| `fulfillment_outcome_key` | Whole Number | Dimension relationship |
| `order_status_key` | Whole Number | Dimension relationship |
| `item_count` | Whole Number | Item count component |
| `quantity` | Whole Number | Recorded units |
| `recorded_line_sales` | Decimal Number | Recorded sales |
| `recorded_discount_amount` | Decimal Number | Recorded discounts |
| `recorded_net_amount` | Decimal Number | Recorded net amounts |
| `recorded_item_profit` | Decimal Number | Recorded profit |
| `reported_discount_rate` | Decimal Number | Source discount band analysis |

The two projections retain 36 of 85 fact-view columns (57.65% fewer columns); this is not a measured memory saving. Preserve every row, including identical-looking projected item records. Never use Remove Duplicates on either projected fact. Item uniqueness is established in the SQL source using the item identifier; validate imported counts and aggregates independently. Do not import `order_key`, `order_item_key`, `order_item_id`, customer identifiers, unnecessary timestamps or repeated dimension labels. The excluded unit price and reported profit ratio are not required for the initial BI scope; revisit only if a documented business requirement demands them.

### Dimensions

| Model table | Source columns |
|---|---|
| DimDate | `full_date` |
| DimDestination | `destination_key`, `market`, `order_region`, `order_country` |
| DimProduct | `product_key`, `product_id`, `product_name`, `category_id`, `category_name`, `department_id`, `department_name` |
| DimShippingMode | `shipping_mode_key`, `shipping_mode` |
| DimCustomerSegment | `customer_segment_key`, `customer_segment` |
| DimFulfillmentOutcome | `fulfillment_outcome_key`, `delivery_status_source` |
| DimOrderStatus | `order_status_key`, `order_status_source` |

Use whole numbers for numeric identifiers; preserve source nulls in unknown members. Retain unknown dimension members except the reserved date member as described below. Generate category display labels using category IDs to keep Electronics (13) and Electronics (37) distinct. Preserve authoritative IDs for product and department grouping; verify labels are unambiguous within each hierarchy. Use market, region and country for geographic reporting; state and city are excluded from the initial model. Do not assume source market or region labels are geographic standards.

## 4. Relationship specification

All relationships are planned one-to-many, with single-direction filtering from dimension to fact. No direct relationship between the two facts, no global bidirectional filters and no automatic many-to-many joins.

| Dimension column | Fact column | Target | State |
|---|---|---|---|
| `DimDate[full_date]` | `order_date` | Both facts | Active |
| `DimDate[full_date]` | `shipping_date` | Both facts | Inactive |
| `DimDestination[destination_key]` | `destination_key` | Both facts | Active |
| `DimShippingMode[shipping_mode_key]` | `shipping_mode_key` | Both facts | Active |
| `DimCustomerSegment[customer_segment_key]` | `customer_segment_key` | Both facts | Active |
| `DimFulfillmentOutcome[fulfillment_outcome_key]` | `fulfillment_outcome_key` | Both facts | Active |
| `DimOrderStatus[order_status_key]` | `order_status_key` | Both facts | Active |
| `DimProduct[product_key]` | `product_key` | Item fact only | Active |

Expected: 15 relationships, 13 active and 2 inactive. Verify dimension key uniqueness, fact key coverage, cardinality and filter direction after import. Hide technical keys and raw numerical components from routine report authoring; use explicit measures. Hiding fields is not a security control.

Product filters naturally propagate only to FactOrderItem. Where order metrics require product membership, obtain distinct parent `order_id` values in the correct filter context and apply them to FactOrderFulfillment with a controlled virtual filter (e.g., `TREATAS` with intersection semantics). Do not count items as orders or sum product-level distinct order counts. When switching to shipping date, evaluate the membership set and target order calculation using shipping-date context on their respective facts; do not calculate membership under the active order-date role first. Verify combined product/date/geography filters and no-product-filter totals against independent SQL.

## 5. Date dimension design

Observed source evidence: 1,134 date members, one reserved key 0 with a NULL date, 1,133 contiguous known dates (2015-01-01 through 2018-02-06), zero unknown date references across both fact tables and both date roles. All 1,133 known surrogate keys differ from YYYYMMDD (range 7465–8597); their generation mechanism was not established. No warehouse key changes are required.

Use actual `date` values exposed by both mart views rather than integer date keys. The focused mart check returned zero NULL order/shipping dates, 65,752 and 180,519 rows, order dates 2015-01-01 through 2018-01-31 and shipping dates 2015-01-03 through 2018-02-06 for both facts.

In Power Query, preserve known dates, exclude the reserved unknown date member from the BI calendar only and append 328 dates through 2018-12-31. Target 1,461 unique, non-null, contiguous days across full calendar years 2015–2018. Generate Year, Quarter, Month Number, Month Name, Month Start, Year Month, Year Month Sort and Day; use chronological sort attributes and mark the table as a date table. Disable automatic date/time for the project. Validate the calendar and all relationship references on each changed snapshot; if unknown dates become referenced or coverage changes, stop and review the calendar policy rather than silently dropping facts.

Order date is the default role; use explicitly labelled shipping-date measures or a controlled date-role selector with `USERELATIONSHIP`. Do not apply both date roles simultaneously by default. Calendar extension does not create transactions. Keep 2018 visibly partial; do not interpret unobserved periods as zero activity. For empty-population validation, keep count measures zero and sums/rates blank as required by the KPI contracts; presentation-only measures may suppress unobserved periods using an explicit coverage rule.

## 6. KPI and validation requirements

Use the existing `docs/data_dictionary/business_kpi_dictionary.md` (17 core contracts) and `reports/sql_analytics/kpi_reference_baseline.csv`. Counts reconcile exactly, commercial sums retain absolute tolerance 0.0001 source units, NULL/BLANK parity is required, and rates/averages use unrounded components. Compare fractional DAX rates against SQL percentages on a consistent scale. Do not use fixed-decimal conversion or round recorded amounts before aggregation. Use explicit count measures with zero for empty populations, blank for empty commercial sums and `DIVIDE` without a zero fallback for undefined rates. Cancellation count uses the independent cancellation flag component; late fulfillment uses eligible orders. Duration averages use eligible sums/counts. Retain cancelled items and negative profits. No currency or accounting recognition is assumed.

Supporting measures include severe late orders (eligible difference at least three calendar days), positive delay days, negative-profit exposure, recorded profit-to-net ratio, portfolio concentration and observed monthly composition. Report findings descriptively and show denominators; no causal conclusions, forecasts or unapproved targets.

Validate imported row counts, source key coverage, column types, null preservation, both date roles, exact counts, full-precision financial totals, empty/zero-eligible populations, product membership and overlapping product groups, distinct category IDs and shared-dimension filter scenarios. Check report interactions, visual totals, chronological sorting and partial-year labels. Record actual results separately; no DAX or report test has passed yet.

## 7. Security, Git and performance

Phase 7.2 must provision or verify a dedicated least-privilege reporting role with only required source access; do not use the administrator account for routine Power BI refresh. Review effective permissions including inherited/PUBLIC privileges and enforce credential entry locally. Prefer access limited to approved projections where practical; verify both allowed and denied access. Review connector encryption behavior rather than automatically accepting an insecure fallback.

Use project-level Git exclusions for `*.pbix`, `**/.pbi/cache.abf` and `**/.pbi/localSettings.json`; retain all existing raw data and credential exclusions. Review any remaining local project state and metadata before staging. PBIP support and actual save behavior remain pending. Source order IDs remain private, are required for membership, and must not appear in public visuals or row-level exports. Hiding keys does not remove imported data. No public publication, history rewrite or force push is authorized. Historical privacy remediation and repository visibility remain deferred to Phase 9.

Monitor memory during import and refresh; keep only required columns, use a single explicit calendar, limit unnecessary visuals, and measure actual report performance before optimization. Maintain the 8 GB development constraint and avoid unnecessary tools or database changes.

## 8. Implementation sequence and references

Next: Phase 7.2 (secure PostgreSQL connectivity), then 7.3 (Power Query), 7.4 (relationships), 7.5–7.7 (DAX and reconciliation), 7.8–7.13 (report design and four pages/interactions), 7.14 (performance), and 7.15 (final validation and documentation). Phase 7 exits only when four functioning pages, documented model and measures, matching SQL–DAX checks and screenshots are verified.

- [Business KPI dictionary](../data_dictionary/business_kpi_dictionary.md)
- [SQL analytics runbook](sql_analytics_runbook.md)
- [Phase 6 completion](phase6_completion.md)
- [Environment checkpoint](../../reports/powerbi/environment_checkpoint.md)
- [Microsoft Learn — Power BI date tables](https://learn.microsoft.com/en-us/power-bi/guidance/model-date-tables)
- [Microsoft Learn — Active and inactive relationships](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-active-inactive)
- [Microsoft Learn — Star schema guidance](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
- [Microsoft Learn — Power BI Desktop projects](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview)
