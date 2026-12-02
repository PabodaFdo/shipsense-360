# ShipSense 360 — Logistics Mart Validation Evidence

## 1. Execution context

| Attribute | Result |
|---|---|
| Specification / step | V3.0 / 5.3A–C |
| Review date | 2026-12-02 |
| Database | shipsense360, PostgreSQL 18.4 |
| Reference snapshot | ETL batch 173; original validated snapshot |
| Evidence source | Developer-supplied local psql terminal results |
| Deployment status | PASS |
| Base and aggregate acceptance | PASS |

This report records the actual execution results supplied by the developer. It is not a new database export or a separate execution. No credentials or customer-level records are included.

## 2. Deployment evidence

| Script / operation | Observed evidence | Status |
|---|---|---|
| `11_create_logistics_order_base.sql` | BEGIN, DO, CREATE VIEW, seven COMMENT statements, COMMIT; exit code 0 | PASS |
| Initial `\dv mart.*` | One standard view, `vw_logistics_order_base` | PASS |
| `12_validate_logistics_order_base.sql` | Final base-view PASS notice, DO, ROLLBACK; exit code 0 | PASS |
| `13_create_logistics_kpi_views.sql` | BEGIN, DO, seven CREATE VIEW and seven COMMENT statements, COMMIT; exit code 0 | PASS |
| Final `\dv mart.*` | Eight standard views owned by postgres | PASS |
| `14_validate_logistics_kpi_views.sql` | Final aggregate PASS notice, DO, ROLLBACK; exit code 0 | PASS |

The creation transactions committed view definitions. The validation transactions rolled back after read-only checks. No warehouse reload was part of this step.

## 3. Base-view acceptance (Step 5.3A)

| Validation category | Observed result |
|---|---|
| Standard view and excluded customer/item identifiers | PASS |
| Row count, unique order IDs and keys, exact order coverage | PASS — 65752 |
| Exact fact and dimension projection | PASS — 65752 orders |
| Row-level eligibility and all KPI components | PASS |
| Global counts, exclusive partitions and duration sums | PASS |
| Four shipping-mode populations and late counts | PASS |
| Cancelled-only filter | PASS — includes 1650 positive-duration cancellations |
| Empty filter | PASS — zero counts and NULL duration sums/rate |

Observed final notice: `PHASE 5.3A LOGISTICS BASE VIEW VALIDATION: PASS`.

## 4. Aggregate acceptance (Steps 5.3B/C)

| View (schema mart) | Observed rows | Independent warehouse comparison | Component rollup |
|---|---:|---|---|
| vw_logistics_kpi_overall | 1 | PASS | PASS |
| vw_logistics_kpi_shipping_mode | 4 | PASS | PASS |
| vw_logistics_kpi_monthly | 37 | PASS | PASS |
| vw_logistics_kpi_market | 5 | PASS | PASS |
| vw_logistics_kpi_region | 23 | PASS | PASS |
| vw_logistics_kpi_customer_segment | 3 | PASS | PASS |
| vw_logistics_kpi_region_mode | 92 | PASS | PASS |

Additional notices: global snapshot baseline (all 19 measures) PASS; four historical shipping-mode baselines PASS. Observed final notice: `PHASE 5.3B AGGREGATE LOGISTICS VIEW VALIDATION: PASS`. Process exit code: 0.

The reference validator verifies the initial snapshot outcome premise, constructs independent fact/dimension aggregates, and performs bidirectional EXCEPT ALL comparisons to detect missing, extra, duplicate or mismatched results. Additive component sums for each grouping also reconcile with the overall view. Rates and averages are not summed during rollup.

## 5. Verified overall measures

All 19 measures match the Step 5.2 reference baseline at the published precision.

| Measure | Observed value |
|---|---:|
| total_orders | 65752 |
| eligible_orders | 62897 |
| late_orders | 36048 |
| on_schedule_orders | 11722 |
| early_orders | 15127 |
| cancelled_orders | 2855 |
| consistent_cancelled_orders | 2855 |
| unknown_outcome_orders | 0 |
| conflicting_outcome_orders | 0 |
| total_actual_shipping_days | 220235 |
| total_scheduled_shipping_days | 184642 |
| total_shipping_days_difference | 35593 |
| late_fulfillment_rate_pct | 57.3127 |
| cancellation_rate_pct | 4.3421 |
| on_schedule_rate_pct | 18.6368 |
| early_fulfillment_rate_pct | 24.0504 |
| avg_actual_shipping_days | 3.501518 |
| avg_scheduled_shipping_days | 2.935625 |
| avg_shipping_days_difference | 0.565893 |

Counts reconcile: 62897 + 2855 + 0 + 0 = 65752; 36048 + 11722 + 15127 = 62897. Duration totals reconcile: 220235 - 184642 = 35593. Rates are percentages on a 0–100 scale; durations are calendar days. The displayed eligible outcome rates sum to 99.9999 due to rounding.

## 6. Observed reporting coverage

| Attribute | Observed value |
|---|---|
| Observed order months | 37 |
| First order month | 2015-01-01 |
| Last order month | 2018-01-01 |
| Unknown month groups | 0 |
| Markets | 5 |
| Market-region pairs | 23 |
| Customer segments | 3 |
| Market-region-mode groups | 92 |

The order reporting period covers January 2015 through January 2018; 2018 is not a full reporting year. Group rows are not separate order populations across views.

## 7. Verified shipping-mode results

| Shipping mode | Orders | Eligible | Late | Late rate (%) |
|---|---:|---:|---:|---:|
| First Class | 10079 | 9602 | 9602 | 100.0000 |
| Same Day | 3571 | 3407 | 1648 | 48.3710 |
| Second Class | 12778 | 12256 | 9803 | 79.9853 |
| Standard Class | 39324 | 37632 | 14995 | 39.8464 |
| Overall | 65752 | 62897 | 36048 | 57.3127 |

First Class has the highest observed late rate; Standard Class has the highest absolute number of eligible late orders. Both rate and volume should be considered in subsequent operational review. The unusual 100% First Class rate merits investigation of source definitions and population composition; it does not establish a causal effect of shipping mode. No business target has been assumed.

## 8. Reproducibility

From the repository root in Windows CMD, run the following commands against the already deployed mart and original reference snapshot when acceptance needs to be reproduced:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/12_validate_logistics_order_base.sql
echo Exit code: %ERRORLEVEL%
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/14_validate_logistics_kpi_views.sql
echo Exit code: %ERRORLEVEL%
```

Expected final PASS notices and exit codes of 0 must both be checked. Deployment scripts and detailed grain definitions are documented in `docs/architecture/logistics_mart_architecture.md`.

## 9. Limitations and conclusion

No failed assertions or deployment errors were reported in the supplied Step 5.3 evidence. The original snapshot acceptance is complete. The tests are not a benchmark and do not establish performance under concurrent use or correctness for arbitrary future snapshots. Cross-mart reconciliation, broader regression testing and downstream BI reconciliation remain pending in their respective phases. No separate Git verification is claimed by this report; the Step 5.3 documentation and SQL checkpoint must be committed and verified locally.
