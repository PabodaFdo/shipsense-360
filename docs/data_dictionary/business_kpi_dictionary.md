# ShipSense 360 — Business KPI Dictionary

## 1. Document control

| Attribute | Value |
|---|---|
| Project | ShipSense 360 — Supply Chain Intelligence & Business Analytics Platform |
| Specification | V3.0 |
| Phase / step | 5 — SQL Analytics and Data Marts / 5.2 |
| Dictionary version | 1.1 |
| Prepared | 2026-12-02 |
| Status | Baseline and KPI contract validation passed; Step 5.2 committed at `8902467`; integrated reconciliation passed at Step 5.7 |
| Database | shipsense360 (PostgreSQL 18.4) |
| Reference snapshot | Permanent ETL batch 173; original validated DataCo snapshot |
| Reference SQL | `sql/queries/09_kpi_reference_baseline.sql` |
| Baseline evidence | `reports/sql_analytics/kpi_reference_baseline.csv` |
| Automated validation SQL | `sql/tests/10_validate_kpi_contracts.sql` |
| Validation evidence | `reports/sql_analytics/kpi_contract_validation.md` |

This dictionary defines the common metric contracts for SQL marts, Python EDA and the future Power BI semantic model. The rules are project analytical conventions, not externally approved company policy or service-level targets. No predictive or inferential metrics are included.

## 2. Source and grain contracts

| Domain | Source | Grain | Business identifier |
|---|---|---|---|
| Logistics | `warehouse.fact_order_fulfillment` | One row per unique order | `order_id` |
| Commercial | `warehouse.fact_order_item` | One row per unique order item | `order_item_id` |

The logistics outcome lookup uses `warehouse.dim_fulfillment_outcome` joined on `fulfillment_outcome_key`. The reference query uses a LEFT JOIN to preserve orders and detect missing outcome lookups. The dimension key is unique. Order-level metrics must not be summed after a one-to-many join to item records. Commercial additive amounts must be aggregated once per order item. When combining domains, aggregate separately at a compatible shared grain before joining.

Default reporting date: order date, via each fact's `order_date_key` to `warehouse.dim_date.date_key` and `full_date`. Shipping-date analysis uses `shipping_date_key` as an explicitly labelled alternative, not a second simultaneous default date filter. Source timestamps have no verified timezone and do not establish confirmed final customer delivery.

Logistics supports order date, shipping mode, destination/market/region, customer segment and relevant outcome/status filters. Product is an item-grain dimension; product-filtered order metrics require a separately defined distinct-order population and must not silently inherit item grain. Commercial supports product/category/department and conformed dimensions. Group categories by source identifiers as well as labels; category IDs 13 and 37 share the Electronics label but are distinct.

## 3. Population and classification rules

The following aliases describe conceptual populations, not physical warehouse columns. They correspond to the CTEs and output aliases in the reference SQL.

| Symbol | Definition | Reference count |
|---|---|---:|
| O | All order-fact rows after applicable filters; one row per unique order | 65752 |
| E | Orders classified ELIGIBLE | 62897 |
| L | Eligible orders labelled `Late delivery` | 36048 |
| T | Eligible orders labelled `Shipping on time` | 11722 |
| A | Eligible orders labelled `Advance shipping` | 15127 |
| C | All orders where `is_shipping_cancelled` is true | 2855 |
| Cc | Orders classified CANCELLED (consistent cancellation) | 2855 |
| U | Orders classified UNKNOWN | 0 |
| X | Orders classified CONFLICT | 0 |
| I | All recorded item-fact rows after applicable filters | 180519 |

Classify orders in the following precedence order, matching the reference SQL:

1. **UNKNOWN:** missing outcome dimension lookup, key 0, NULL outcome label or a label outside the four recognized source labels.
2. **CONFLICT:** recognized outcome but cancellation flag disagrees with the label `Shipping canceled`, or the source late indicator disagrees with the expected value (1 for `Late delivery`, otherwise 0).
3. **CANCELLED:** consistent cancelled order. The sign of the shipping duration difference is not used to reclassify it.
4. **CONFLICT:** recognized non-cancelled order whose duration difference does not match its outcome: late must be positive, advance negative, and on-time zero.
5. **ELIGIBLE:** remaining recognized, consistent non-cancelled orders.

The current schema requires all fact classification inputs and durations to be NOT NULL. The rule above assumes these constraints remain enforced. If the schema changes to allow NULL durations or flags, explicitly revise and test classification before using the metrics; do not silently impute missing values. A missing/unrecognized outcome is classified UNKNOWN before flag conflict checks.

The exclusive classification partition is `O = E + Cc + U + X`; the eligible outcome partition is `E = L + T + A`. Cancellation KPI C is independently defined by the source flag and can overlap UNKNOWN or CONFLICT in a future snapshot. Therefore do not use C in place of Cc for the exclusive partition. In the verified snapshot C equals Cc.

All three duration averages use E, the same eligible population as the fulfillment rates. Cancelled orders are excluded even when their duration difference is positive. In the verified snapshot, 1650 cancelled orders have positive differences. The rate measures observed source-classified fulfillment performance, not confirmed final delivery or future risk.

Commercial population I includes all recorded order items, including items associated with cancelled orders, unless a report explicitly applies a narrower filter. Recorded commercial values do not imply accounting recognition or realized revenue.

## 4. Calculation conventions

- Counts are additive across disjoint groups at their declared grain. Distinct counts across overlapping populations must be recomputed. Count zero is valid for an empty population.
- Quantity and recorded item amounts are additive across disjoint item populations. PostgreSQL SUM returns NULL for no input rows; do not silently turn an undefined amount into zero. The current fact columns are NOT NULL. Any future change requires explicit missing-measure rules.
- Percentages are expressed on a 0–100 scale in the reference SQL. Use `100.0 * numerator / NULLIF(denominator, 0)`. Zero denominator returns NULL, not 0%. A zero numerator with a positive denominator returns 0%. In Power BI, a fractional DIVIDE result may be formatted as a percentage; do not multiply it by 100 again.
- Duration averages are calculated as eligible duration sums divided by eligible counts, with safe division. No eligible orders returns NULL. Actual duration is a calendar-day measure, not elapsed hours/24. The signed difference is actual minus scheduled; negative means earlier than scheduled.
- Preserve numerator, denominator and duration sums for rollups. Recompute ratios and averages from combined components; do not average subgroup percentages or averages without weights.
- Preserve stored DOUBLE PRECISION financial values. Do not multiply line sales by quantity again, reconstruct amounts from reported rates, or infer a currency. Financial aggregate reconciliation uses absolute tolerance 0.0001 source units; integer counts and duration sums reconcile exactly. Reference rate and average outputs are rounded to four and six decimal places respectively. Round only at the output/presentation layer, not before aggregating.
- A missing reporting group is not automatically a zero-activity group; a calendar scaffold and explicit reporting semantics may be needed. A small denominator must be visible when comparing groups; no arbitrary minimum-volume threshold or SLA target is approved at this checkpoint.

## 5. Logistics KPI contracts

All LOG metrics use order grain and the default order-date basis in Section 2. Filters apply before aggregation. `COUNT` and `SUM` below refer to the declared population; the validation aliases map directly to the reference SQL output.

| ID | Metric and business purpose | Numerator / calculation | Denominator | Population and exclusions | Unit | SQL validation alias | Verified baseline |
|---|---|---|---|---|---|---|---:|
| LOG-01 | Total Unique Orders — measure demand volume | COUNT(*) at verified order grain; reconcile COUNT(DISTINCT order_id) | N/A | O; include cancelled, unknown, conflicting | orders | `total_orders`, `unique_orders` | 65752 |
| LOG-02 | Eligible Non-Cancelled Orders — expose fulfillment KPI coverage | COUNT(E) | N/A | E; exclude Cc, U, X | orders | `eligible_orders` | 62897 |
| LOG-03 | Observed Late-Fulfillment Count — quantify eligible late orders | COUNT(L) | N/A | E restricted to Late delivery | orders | `late_orders` | 36048 |
| LOG-04 | Observed Late-Fulfillment Rate — share of eligible orders late | 100 × COUNT(L) | COUNT(E) | E; exclude Cc, U, X | % | `late_fulfillment_rate_pct` | 57.3127 |
| LOG-05 | Cancellation Count — quantify flagged cancellations | COUNT(C) | N/A | O restricted to true cancellation flag; independent of classification | orders | `cancelled_orders` | 2855 |
| LOG-06 | Cancellation Rate — share of all orders flagged cancelled | 100 × COUNT(C) | COUNT(O) | All O, including unknown/conflicting | % | `cancellation_rate_pct` | 4.3421 |
| LOG-07 | Average Actual Shipping Duration — describe observed shipping time | SUM(actual_shipping_calendar_days over E) | COUNT(E) | E | calendar days | `avg_actual_shipping_days` | 3.501518 |
| LOG-08 | Average Scheduled Shipping Duration — describe scheduled time | SUM(scheduled_shipping_days over E) | COUNT(E) | E | days | `avg_scheduled_shipping_days` | 2.935625 |
| LOG-09 | Average Shipping Duration Difference — describe signed schedule deviation | SUM(shipping_days_difference over E) | COUNT(E) | E | days (signed) | `avg_shipping_days_difference` | 0.565893 |
| LOG-10 | Observed On-Schedule Rate — share exactly on schedule | 100 × COUNT(T) | COUNT(E) | E restricted to Shipping on time for numerator | % | `on_schedule_rate_pct` | 18.6368 |
| LOG-11 | Observed Early-Fulfillment Rate — share ahead of schedule | 100 × COUNT(A) | COUNT(E) | E restricted to Advance shipping for numerator | % | `early_fulfillment_rate_pct` | 24.0504 |

For LOG-04, LOG-06, LOG-10 and LOG-11 use safe division (Section 4). For LOG-07 through LOG-09 use the same eligible count and corresponding sums. Do not conflate LOG-10 (exact schedule) with a combined on-or-before-schedule rate. Counts in LOG-01, LOG-02, LOG-03 and LOG-05 return 0 for empty populations; rates and averages return NULL where their denominator is zero.

## 6. Commercial KPI contracts

All COM metrics use item grain, order-date reporting by default, and population I. No cancellation exclusion by default. There is no denominator for these additive KPIs. Null and empty-population treatment follows Section 4.

| ID | Metric and business purpose | Calculation / numerator | Denominator | Unit | SQL validation alias | Verified baseline |
|---|---|---|---|---|---|---:|
| COM-01 | Total Order Items — quantify recorded line activity | COUNT(*) at item grain; reconcile COUNT(DISTINCT order_item_id) | N/A | items | `total_order_items`, `unique_order_items` | 180519 |
| COM-02 | Total Quantity — quantify recorded units | SUM(quantity) | N/A | units | `total_quantity` | 384079 |
| COM-03 | Recorded Line Sales — compare recorded item sales | SUM(recorded_line_sales) | N/A | source amount units | `total_recorded_line_sales` | 36784735.01340342 |
| COM-04 | Recorded Discount Amount — compare recorded discounts | SUM(recorded_discount_amount) | N/A | source amount units | `total_recorded_discount_amount` | 3730378.402592481 |
| COM-05 | Recorded Net Amount — compare recorded net amounts | SUM(recorded_net_amount) | N/A | source amount units | `total_recorded_net_amount` | 33054402.38023793 |
| COM-06 | Recorded Item Profit — compare source-reported item profitability amounts | SUM(recorded_item_profit), retaining negative values | N/A | source amount units | `total_recorded_item_profit` | 3966902.9740503156 |

COM-01 returns 0 for an empty population; COM-02 through COM-06 return NULL if there are no input rows in the direct aggregate. Do not use published discount rates or profit ratios to reconstruct recorded amounts. Unit price and published rates are non-additive and not part of this KPI catalogue. Profit margin and accounting revenue are not defined here because source semantics and accounting recognition are not independently established.

## 7. Supporting measures and reconciliation identities

| SQL alias | Meaning | Verified baseline |
|---|---|---:|
| `on_schedule_orders` | COUNT(T) | 11722 |
| `early_orders` | COUNT(A) | 15127 |
| `consistent_cancelled_orders` | COUNT(Cc) | 2855 |
| `unknown_outcome_orders` | COUNT(U) | 0 |
| `conflicting_outcome_orders` | COUNT(X) | 0 |
| `total_actual_shipping_days` | SUM(actual duration over E) | 220235 |
| `total_scheduled_shipping_days` | SUM(scheduled duration over E) | 184642 |
| `total_shipping_days_difference` | SUM(signed difference over E) | 35593 |

Verified identities:

- 62897 + 2855 + 0 + 0 = 65752.
- 36048 + 11722 + 15127 = 62897.
- 220235 - 184642 = 35593.
- Eligible outcome rates sum to 100% before rounding (99.9999% at the reference display precision).

## 8. SQL validation and reproducibility

Each KPI's validation query is implemented by the named output alias in `sql/queries/09_kpi_reference_baseline.sql`, calculated directly from the validated fact tables rather than a future mart. The query uses a guarded, repeatable-read, read-only transaction and ends with ROLLBACK.

Run from the Windows CMD repository root:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/queries/09_kpi_reference_baseline.sql -o "%TEMP%\shipsense360_phase5_kpi_baseline.txt"
```

Inspect both result records, not only the process exit code. The reference script reports PASS/FAIL columns; these do not themselves raise exceptions. The original and subsequent developer-supplied baseline executions ended in ROLLBACK and reported all ten checks PASS, with identical displayed results. A separate baseline process exit code was not supplied.

| Validation output | Result |
|---|---|
| `order_grain_check` | PASS |
| `population_partition_check` | PASS |
| `eligible_outcome_check` | PASS |
| `duration_reconciliation_check` | PASS |
| `item_grain_check` | PASS |
| `quantity_baseline_check` | PASS |
| `recorded_sales_check` | PASS |
| `recorded_discount_check` | PASS |
| `recorded_net_amount_check` | PASS |
| `recorded_item_profit_check` | PASS |

The CSV evidence transcribes the supplied execution's output values, including original displayed precision and checks; it is not a new database export. The hard-coded source references in the script apply only to the original snapshot. All four financial checks passed the 0.0001 absolute tolerance.

### Step 5.2C — Automated contract validation

The baseline duration reconciliation expression was revised to use NULL-safe `IS NOT DISTINCT FROM` comparison so that two NULL duration expressions in an empty eligible population do not imply a failure. The subsequent baseline execution preserved all previously observed values. The synthetic validation script independently exercises this NULL-safe rule; the local baseline source edit has not been separately inspected in the supplied evidence.

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/tests/10_validate_kpi_contracts.sql
echo Exit code: %ERRORLEVEL%
```

| Validation scope | Observed result |
|---|---|
| Synthetic outcome classifications | 21/21 PASS |
| Synthetic aggregate population scenarios | 5/5 PASS |
| Actual filtered logistics shipping-mode groups | 4/4 PASS |
| Weighted logistics snapshot rollup | PASS |
| Actual filtered commercial shipping-mode groups and financial rollup | PASS (4 groups) |
| Empty commercial population (zero count, NULL sums) | PASS |
| Overall automated validation | PASS |
| Automated validation process exit code | 0 |
| Transaction completion | ROLLBACK |

The synthetic tests cover known, unknown, conflicting and cancelled outcomes; positive-duration cancellations; empty and zero-eligible populations; zero late counts; and overlapping cancellation flags and invalid outcomes. The filtered tests use actual warehouse data and independent reference predicates/filters. The script is snapshot-specific and raises exceptions on failed assertions. It replicates the KPI logic for validation; it does not execute future mart views or DAX measures. Those implementations require independent reconciliation under equivalent filters in later steps. See the validation evidence report for observed shipping-mode counts and rates.

## 9. Historical coverage and interpretation limits

Order dates: 2015-01-01 through 2018-01-31. Shipping dates: 2015-01-03 through 2018-02-06. The 2018 annual period is incomplete; January 2015 shipping and February 2018 shipping do not span the full calendar month. Date boundaries alone do not establish complete observation coverage. Avoid treating missing future periods as zero activity.

Source timestamps indicate shipment, not confirmed final receipt. The observed late-fulfillment rate is descriptive and cannot establish a causal explanation or predict an individual order's outcome. Financial measures preserve validated source fields but have no verified currency or accounting recognition. Operational targets and externally approved SLAs are not available. Comparisons must disclose population size, filter context and reporting period.

## 10. Change control and next step

Any change to grain, eligibility, date basis, financial semantics or denominator must update this dictionary, the reference SQL, validation evidence and all dependent SQL/EDA/BI calculations together. Retain the initial snapshot reference evidence as historical evidence, not as universal targets.

Version 1.1 records the successful Step 5.2C validation and links its evidence without changing the 17 KPI definitions or reference baseline values.

Phase 5 status update (2026-12-02): Steps 5.2–5.7 are verified and committed, including the revision 2 integrated reconciliation (latest checkpoint `da35cfa`). The final Phase 5 documentation checkpoint remains pending. The next analytical phase is Python EDA, followed by Power BI/DAX; both must reconcile to these contracts. This administrative status update does not change KPI contract version 1.1 or any metric definition.
