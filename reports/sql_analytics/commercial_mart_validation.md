# ShipSense 360 — Commercial Intelligence Mart Validation

## 1. Execution evidence

| Attribute | Value |
|---|---|
| Date | 2026-12-02 |
| Phase / step | 5.4A–C |
| Database | `shipsense360` |
| Reference snapshot | Batch 173 |
| KPI contract | Business KPI Dictionary v1.1 |
| Evidence source | Developer-supplied PostgreSQL terminal output |
| Technical result | PASS |

This report transcribes and interprets the actual local deployment and validation results. It does not claim a separate database execution. No individual item records or credentials are reproduced.

## 2. Failure and recovery record

The initial metadata listing showed only eight existing logistics views. The first execution of `sql/tests/16_validate_commercial_item_base.sql` stopped at its initial metadata assertion with `ERROR: View type or excluded identifiers/measures mismatch` and psql exit code 3. The commercial base view was absent; the evidence does not establish why deployment had not occurred.

The developer confirmed the creation file existed and executed `sql/marts/15_create_commercial_item_base.sql`. The transaction reported CREATE VIEW, comments, COMMIT and exit code 0. Metadata then showed nine views, including the new commercial base view and all eight logistics views. Rerunning script 16 produced the final PASS notice, ROLLBACK and exit code 0. No warehouse reset or reload was required. The failed validation was read-only and did not modify warehouse data.

## 3. Base view validation

| Validation category | Result |
|---|---|
| Standard view and excluded customer/order-grain measures | PASS |
| Unique item IDs and keys, exact coverage and distinct parent orders | PASS |
| Exact fact and dimension projection | PASS |
| Six commercial KPI baselines and financial tolerance | PASS |
| Observed shipping-mode and category filters | PASS |
| Electronics category IDs 13 and 37 retained | PASS |
| Cancelled items and negative recorded profit retained | PASS |
| Empty population: zero count, NULL quantity/financial sums | PASS |

Final notice: `PHASE 5.4A COMMERCIAL BASE VIEW VALIDATION: PASS`.

| Observed attribute | Value |
|---|---:|
| View rows / unique item IDs | 180519 |
| Distinct parent orders | 65752 |
| Total quantity | 384079 |
| Cancelled-outcome items | 7754 |
| Negative recorded item-profit items | 33784 |
| Observed products | 118 |
| Observed categories | 51 |
| Observed departments | 11 |

Cancelled and negative-profit items remain part of the default commercial population. These item-level characteristics may overlap and are not order-level cancellation measures or verified accounting losses.

## 4. Aggregate view deployment and validation

`sql/marts/17_create_commercial_kpi_views.sql` reported nine CREATE VIEW statements, comments, COMMIT and exit code 0. The supplied post-deployment metadata excerpt shows all ten commercial views but ends before the logistics rows and total count. The expected combined inventory is 18 views (eight existing logistics and ten commercial); a complete fresh inventory count is not independently shown in that excerpt.

`sql/tests/18_validate_commercial_kpi_views.sql` reported the following results:

| View (schema `mart`) | Observed groups | Warehouse comparison and additive rollup |
|---|---:|---|
| `vw_commercial_kpi_overall` | 1 | PASS |
| `vw_commercial_kpi_monthly` | 37 | PASS |
| `vw_commercial_kpi_product` | 118 | PASS |
| `vw_commercial_kpi_category` | 51 | PASS |
| `vw_commercial_kpi_department` | 11 | PASS |
| `vw_commercial_kpi_customer_segment` | 3 | PASS |
| `vw_commercial_kpi_market` | 5 | PASS |
| `vw_commercial_kpi_region` | 23 | PASS |
| `vw_commercial_kpi_shipping_mode` | 4 | PASS |

The aggregate validation also reported PASS for the six-measure warehouse snapshot baseline, separate Electronics category identities and 37 observed order months without an unknown month group. The script ended with `PHASE 5.4C COMMERCIAL AGGREGATE VIEW VALIDATION: PASS`, DO, ROLLBACK and exit code 0.

The nine summaries contain 253 result rows collectively. These are overlapping representations of the same item population, not 253 distinct business entities or stored fact rows. Each view reconciles independently to the global baseline.

## 5. Financial and quantity reconciliation

| Measure | Original reference | Base-view execution | Aggregate-view execution |
|---|---:|---:|---:|
| Total order items | 180519 | 180519 | 180519 |
| Total quantity | 384079 | 384079 | 384079 |
| Recorded line sales | 36784735.013379842 | 36784735.01340342 | 36784735.01340458 |
| Recorded discount amount | 3730378.4025925691 | 3730378.402592481 | 3730378.4025927023 |
| Recorded net amount | 33054402.3802166134 | 33054402.38023793 | 33054402.380243767 |
| Recorded item profit | 3966902.974050357 | 3966902.9740503156 | 3966902.9740504 |

Counts and quantities reconcile exactly. All financial aggregates pass the absolute tolerance of 0.0001 source units. The small differences are consistent with floating-point summation order and do not establish changes to stored records. Exact projected item values were separately validated by script 16. Display rounding is not used as an acceptance criterion.

## 6. Category identity evidence

| Category ID | Label | Order items | Quantity | Recorded line sales | Recorded item profit |
|---:|---|---:|---:|---:|---:|
| 13 | Electronics | 1127 | 3375 | 115355.24992873972 | 12264.90004657 |
| 37 | Electronics | 2029 | 6061 | 255679.39325915388 | 28626.47987107702 |

Category 37 recorded about 2.22 times the line sales of category 13. Grouping by category label alone would hide this distinction. The observed results are historical descriptive measures and do not establish causal effects or realized profit.

## 7. Date coverage

| Attribute | Observed value |
|---|---|
| Observed order-month groups | 37 |
| First order month | 2015-01-01 |
| Last order month | 2018-01-01 |
| Unknown month groups | 0 |

The default date role is order date. The 2018 order-date coverage ends in January; comparisons with complete annual periods require equivalent coverage. Observed months do not establish independent source completeness.

## 8. Reproducibility

From the repository root, using the original validated snapshot:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/16_validate_commercial_item_base.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/18_validate_commercial_kpi_views.sql
```

Check `echo Exit code: %ERRORLEVEL%` immediately after each command in Windows CMD. Successful assertions produce PASS notices and exit code 0; a failed assertion raises an exception. These are snapshot-specific tests; they must be revised for future expanded populations. No need to repeat successful executions solely for this documentation checkpoint.

## 9. Conclusion and remaining work

All ten commercial views were deployed and the base and nine aggregate views passed their respective validation scripts. No unresolved technical failure is visible in the supplied results. The complete combined view inventory count and final Git checkpoint remain to be verified. Step 5.5 business queries, Step 5.6 performance review, Step 5.7 full reconciliation and Step 5.8 final Phase 5 documentation remain pending. Financial currency, accounting recognition and causal explanations are outside the verified evidence.
