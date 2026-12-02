# ShipSense 360 — KPI Contract Validation Evidence

## 1. Execution context

| Attribute | Value |
|---|---|
| Specification | V3.0 |
| Phase / step | 5 — SQL Analytics and Data Marts / 5.2C |
| Review date | 2026-12-02 |
| Database | shipsense360; PostgreSQL 18.4 |
| Reference snapshot | Original validated DataCo snapshot, permanent ETL batch 173 |
| Reference SQL | `sql/queries/09_kpi_reference_baseline.sql` |
| Automated test SQL | `sql/tests/10_validate_kpi_contracts.sql` |
| KPI dictionary | `docs/data_dictionary/business_kpi_dictionary.md` (v1.1) |
| Evidence origin | Developer-supplied PostgreSQL and Windows CMD output, transcribed for this report |
| Transaction mode | Repeatable read, read only |
| Overall automated validation | PASS |
| Automated validation exit code | 0 |

This report records actual supplied execution results. It does not represent a new database execution performed while preparing the report. No synthetic records were inserted into warehouse tables.

## 2. Reference baseline recheck

All 37 displayed output fields matched the original reference output in `kpi_reference_baseline.csv`, including the ten PASS indicators. The supplied recheck ended with ROLLBACK; a separate process exit code was not supplied for that command.

| Measure | Observed result |
|---|---:|
| Total orders | 65752 |
| Eligible orders | 62897 |
| Late orders | 36048 |
| On-schedule orders | 11722 |
| Early orders | 15127 |
| Cancellation-flagged orders | 2855 |
| Consistent cancelled orders | 2855 |
| Unknown outcomes | 0 |
| Conflicting outcomes | 0 |
| Late-fulfillment rate (%) | 57.3127 |
| Cancellation rate (%) | 4.3421 |
| On-schedule rate (%) | 18.6368 |
| Early-fulfillment rate (%) | 24.0504 |
| Total actual shipping days (eligible) | 220235 |
| Total scheduled shipping days (eligible) | 184642 |
| Total shipping days difference (eligible) | 35593 |
| Average actual shipping days | 3.501518 |
| Average scheduled shipping days | 2.935625 |
| Average shipping days difference | 0.565893 |
| Total order items | 180519 |
| Total quantity | 384079 |
| Recorded line sales | 36784735.01340342 |
| Recorded discount amount | 3730378.402592481 |
| Recorded net amount | 33054402.38023793 |
| Recorded item profit | 3966902.9740503156 |

Financial totals are in source amount units, not a verified currency. All four financial baseline checks passed the absolute tolerance of 0.0001.

## 3. Automated validation results

| Scope | Result | Coverage |
|---|---|---|
| Synthetic classifications | PASS | 21 expected classifications |
| Synthetic aggregate scenarios | PASS | 5 populations, including empty and invalid-only populations |
| Filtered logistics | PASS | 4 observed shipping-mode groups compared with independent predicates |
| Weighted logistics rollup | PASS | Counts, duration sums, rates and averages reconciled |
| Filtered commercial | PASS | 4 shipping-mode groups; independent fact-only filters and item grain |
| Commercial financial rollup | PASS | Quantity and four recorded financial amounts reconciled |
| Empty commercial population | PASS | Zero count and NULL quantity/financial sums |
| Overall validation | PASS | Exception-based assertions completed |
| Process exit code | 0 | Windows CMD ERRORLEVEL following automated validation |

The 21 classification fixtures and 5 aggregate scenarios form 26 synthetic assertions; other validation categories contain multiple checks and should not be represented as a single invented total test count.

## 4. Observed logistics results by shipping mode

| Shipping mode | Total orders | Eligible orders | Late orders | Late rate (%) |
|---|---:|---:|---:|---:|
| First Class | 10079 | 9602 | 9602 | 100.0000 |
| Same Day | 3571 | 3407 | 1648 | 48.3710 |
| Second Class | 12778 | 12256 | 9803 | 79.9853 |
| Standard Class | 39324 | 37632 | 14995 | 39.8464 |
| Overall (recomputed) | 65752 | 62897 | 36048 | 57.3127 |

The overall row is reconciled from the supplied group counts. The rate is 100 × 36048 / 62897, rounded to four decimal places. An unweighted mean of the four displayed group rates would be 67.0507% and would not represent the overall eligible population.

First Class has the highest observed late-fulfillment rate, while Standard Class has the largest absolute late-order count. The First Class result is an unusual pattern requiring investigation of source semantics, schedule definitions and subgroup composition. These observations are descriptive and do not establish causes, future risks or the effectiveness of interventions. No service-level target or verified final customer delivery timestamp is available.

## 5. Execution evidence

The following notice messages are transcribed from the supplied terminal output; repeated psql filename and line-number prefixes are omitted for readability.

```text
BEGIN
NOTICE: PASS: 21 synthetic classifications and 5 population scenarios
NOTICE: PASS: logistics mode First Class; orders=10079, eligible=9602, late=9602, late_pct=100.0000
NOTICE: PASS: logistics mode Same Day; orders=3571, eligible=3407, late=1648, late_pct=48.3710
NOTICE: PASS: logistics mode Second Class; orders=12778, eligible=12256, late=9803, late_pct=79.9853
NOTICE: PASS: logistics mode Standard Class; orders=39324, eligible=37632, late=14995, late_pct=39.8464
NOTICE: PASS: all 4 logistics mode groups and weighted snapshot rollup
NOTICE: PASS: all 4 commercial mode groups, item grain and financial rollup
NOTICE: PASS: empty commercial population (zero count, NULL sums)
NOTICE: PHASE 5.2C KPI CONTRACT VALIDATION: PASS
DO
ROLLBACK
Exit code: 0
```

## 6. Reproduction

From the repository root in Windows CMD, with the original committed snapshot available:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/queries/09_kpi_reference_baseline.sql -o "%TEMP%\shipsense360_phase5_kpi_baseline_recheck.txt"
echo Exit code: %ERRORLEVEL%
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/tests/10_validate_kpi_contracts.sql
echo Exit code: %ERRORLEVEL%
```

Inspect the baseline PASS/FAIL fields as well as the exit code. The automated test script raises exceptions on failed assertions. It uses the existing warehouse and CTE-based synthetic fixtures without changing permanent tables.

## 7. Limitations and follow-up

- The tests are tied to the original snapshot counts and financial reference totals. An expanded dataset requires revised acceptance baselines.
- The synthetic tests exercise replicated KPI classification and aggregation logic, not the deployed mart views. Direct mart tests, representative additional filters, join fan-out and key checks remain Phase 5.7 work; DAX reconciliation remains Phase 7 work.
- The baseline recheck confirms identical results for the nonempty snapshot. The requested local NULL-safe code modification must be confirmed in the staged source during Git review; synthetic tests independently passed the empty-population rule.
- All four commercial mode groups passed, but individual commercial-mode financial values were not printed in the supplied output and are not invented here.
- The supplied outputs establish local execution success, not production readiness or externally approved business definitions.

Step 5.2C is technically verified. Step 5.2D (documentation and Git checkpoint) must be confirmed before proceeding to Step 5.3 — Logistics Performance Mart.
