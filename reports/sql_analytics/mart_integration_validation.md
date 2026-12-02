# ShipSense 360 — Integrated Mart Reconciliation

**Project:** ShipSense 360 | V3.0  
**Step:** 5.7 — Reconciliation and validation  
**Evidence date:** 2026-12-02 (UTC+05:30)  
**Snapshot:** Initial committed ETL Batch 173  
**Status:** Technical PASS; Git checkpoint pending at report preparation.

## 1. Executive summary

The revised integrated acceptance script passed all nine validation blocks, including seven representative filter scenarios. The supplied PostgreSQL terminal output reports the final `PHASE 5.7 INTEGRATED MART RECONCILIATION: PASS` notice, `ROLLBACK`, and psql exit code 0. All 65,752 orders and 180,519 item records reconcile at their respective grains. The cross-mart and warehouse relationship comparisons reported zero mismatches. The 18 existing standard views are retained (eight logistics and ten commercial).

This report interprets the developer's actual local execution evidence and the supplied revision 2 SQL source. It is not an independent connection to the database. Previous Phase 4 and Phase 5 evidence remains part of the reconciliation chain.

## 2. Failure and resolution

| Attribute | Initial execution | Revised execution |
|---|---|---|
| Script | `23_validate_mart_integration.sql`, original | Same file, revision 2 |
| Statement structure | Single PL/pgSQL `DO` block | Nine named `DO` blocks |
| Statement timeout | 120 seconds for the entire block | 120 seconds per block |
| Relationship strategy | Wide-view existence and anti-existence comparisons | Materialized projections and set-based full joins |
| Result | Metadata and grain PASS; timeout during relationship expression | All nine blocks PASS |
| psql exit code | 3 | 0 |

The original run stopped with `ERROR: canceling statement due to statement timeout` at the relationship assertion (script line 376, inline block line 53). The error did not establish a data mismatch. The cumulative timeout and potentially expensive wide-view comparison were implementation concerns; the failed query's execution plan was not captured, so the exact cause and individual contribution of each revision are not established.

Revision 2 preserved the relationship coverage checks and all remaining acceptance requirements. Each block remains within the same read-only repeatable-read transaction, preserving a consistent snapshot. The 120-second statement timeout and five-second lock timeout remain in place. The successful run is evidence that the revised test completes under these safeguards; no precise before/after runtime improvement is claimed. No warehouse reload, persistent schema/index modification, or global configuration change was required.

## 3. Validation coverage and results

| Block | Observed result |
|---|---|
| `snapshot_metadata` | PASS: Batch 173 SUCCEEDED, source/staging counts 180,519; 18 standard views (8 logistics, 10 commercial) |
| `grain` | PASS: exact business-key and surrogate-key coverage of both facts, 65,752 unique orders, 180,519 unique items, 65,752 distinct item parents |
| `relationships` | PASS: 180,519 joined records; zero orphans, parents without items or shared-attribute mismatches; zero warehouse shared-key mismatches |
| `unknown_members` | PASS: one reserved key-zero member in each of seven dimensions; no unexpected unknown references; read-only LEFT JOIN fixture |
| `eligibility` | PASS: known source outcome labels, cancellation flags, late indicators and non-cancelled duration signs are consistent |
| `filters` | PASS: all seven representative scenarios, exact count/duration/quantity and derived KPI comparisons, financial tolerance and NULL semantics |
| `fanout` | PASS: safe pre-aggregated order-grain join reconciles; raw join diagnostic demonstrates duplication |
| `weighted` | PASS: rollup of 92 region-mode groups, additive components, four rates and three duration averages |
| `product_membership` | PASS: explicit category 13 distinct-parent membership reconciles with independent warehouse calculations |

Both facts share six conformed dimensions, with the date dimension used in two roles (seven shared foreign-key roles). The item fact also references the product dimension. Revision 2 compares both shared dimension keys and reporting attributes using null-safe row comparisons. The full joins detect missing parent or child coverage in addition to value discrepancies.

## 4. Filtered reconciliation

| Scenario | Orders | Eligible | Late | Items | Quantity | Late rate (%) |
|---|---:|---:|---:|---:|---:|---:|
| All history | 65752 | 62897 | 36048 | 180519 | 384079 | 57.3127 |
| Order month September 2017 | 1723 | 1640 | 941 | 5189 | 10502 | 57.3780 |
| Shipping month February 2018 | 248 | 237 | 159 | 248 | 248 | 67.0886 |
| Europe / Standard Class / order year 2017 | 5353 | 5132 | 2023 | 12704 | 24634 | 39.4193 |
| Cancelled only | 2855 | 0 | 0 | 7754 | 16488 | NULL |
| Unknown outcome only | 0 | 0 | 0 | 0 | NULL | NULL |
| Empty filter | 0 | 0 | 0 | 0 | NULL | NULL |

All seven scenarios passed independent fact/mart comparisons. The test uses half-open date intervals and explicit order-date or shipping-date roles. Commercial items are selected by qualifying parent-order membership, justified by the preceding shared-key and reporting-attribute checks. The assertion covers all commercial measures even though the notice prints only counts, quantity and late rate.

Cancelled orders remain in total order counts and their items remain in commercial measures. They are excluded from eligible fulfillment duration and rate calculations. The cancelled-only scenario asserts a 100% cancellation rate, NULL fulfillment rates and eligible duration measures. Empty scenarios assert zero counts, NULL cancellation rate, quantity and recorded financial sums. An unknown-only filter is empty in this snapshot; it does not demonstrate behavior on a populated unknown-outcome population. The separate fixture checks reserved and unmatched lookup behavior without inserting records, and script 10 provides earlier synthetic eligibility coverage.

## 5. Overall KPI reconciliation

| Logistics measure | Actual result |
|---|---:|
| Total orders | 65752 |
| Eligible orders | 62897 |
| Late orders | 36048 |
| Cancelled orders | 2855 |
| Late-fulfillment rate (%) | 57.3127 |
| Cancellation rate (%) | 4.3421 |
| Average actual shipping calendar days | 3.501518 |
| Average scheduled shipping days | 2.935625 |
| Average signed duration difference (days) | 0.565893 |

Additional components asserted in the all-history block against historical references: 11,722 on-schedule orders; 15,127 early orders; 2,855 consistently cancelled orders; zero unknown/conflicting orders; eligible actual, scheduled and signed difference sums of 220,235, 184,642 and 35,593 days respectively. The all-history block reconciles all 19 logistics overall view measures and all six commercial overall view measures with its independently checked base-view results.

### Commercial totals and historical source/core references

| Measure | Historical reference (Phase 4 report) | Printed overall mart result | Absolute difference |
|---|---:|---:|---:|
| Order items | 180519 | 180519 | 0 |
| Quantity | 384079 | 384079 | 0 |
| Recorded line sales | 36784735.01337984 | 36784735.013398364 | 0.000018524 |
| Recorded discount amount | 3730378.402592569 | 3730378.4025927507 | 0.0000001817 |
| Recorded net amount | 33054402.380216613 | 33054402.38023273 | 0.000016117 |
| Recorded item profit | 3966902.974050357 | 3966902.9740503 | 0.000000057 |

The displayed absolute differences are decimal calculations from the printed mart totals and historical reference strings in `reports/etl/warehouse_reconciliation.csv`. All four are within the existing absolute tolerance of 0.0001. Script 23 also separately compares the all-history base results with historical source/core references and the overall views with the base results. Small floating-point differences are consistent with different summation orders; no change to stored measures or tolerance was made.

Source-to-warehouse validation is supported by the earlier committed Batch 173 report (27 PASS rows, including exact source/staging/core and fact coverage checks). Script 23 checks audit/staging counts and reconciles current mart totals to available historical references; it does not reread the source CSV, reverify the source checksum, or repeat the entire ETL reconciliation. Recorded financial values are source amount units, not verified accounting revenue or profit, and currency is not established. Fulfillment durations are shipping calendar-day measures, not confirmed customer receipt times.

## 6. Fan-out and weighted rollups

### Fan-out demonstration

| Measure | Safe order-grain join | Deliberately incorrect raw item join |
|---|---:|---:|
| Order count | 65752 | 180519 |
| Eligible orders | 62897 | Not printed |
| Late-order components | 36048 | 98977 |
| Item records | 180519 | Not printed |
| Quantity | 384079 | Not printed |

The safe join first groups commercial items by `order_id`, then joins the unique parent summaries to logistics. A raw order-to-item join repeats order-level components and would overcount orders by 114,767 (174.5453% above the correct count). The raw join results are diagnostic values, not KPIs.

### Weighted rollup

Across 92 disjoint market-region-shipping-mode groups, the script reconciled summed counts and eligible duration components, then recomputed four rates and three averages from their correct denominators. The weighted late rate is 57.3127%, whereas the unweighted mean of the displayed group rates is 66.3584% (9.0457 percentage points higher). The latter is not the overall order-level KPI. These rules must carry forward to Python aggregates and DAX measures.

### Category-filtered parent membership

Category 13 (Electronics) has 1,127 item records, 1,113 distinct parent orders and 617 late parent orders. The actual test materializes `SELECT DISTINCT order_id` from the filtered commercial view and joins it to the logistics base; the warehouse reference uses distinct order counts. This avoids repeating orders when several matching items belong to one order. An EXISTS semi-join is another possible implementation but is not the executed revision 2 membership query. Category 37 remains a separate category with the same label. The eligible parent denominator is not printed, so a category-specific eligible late rate is not asserted from these counts. Distinct parent counts are not additive across overlapping product/category groups.

## 7. Reproducibility and safety

Run from the repository root in Windows CMD against the populated initial snapshot:

```cmd
findstr /C:"Revision 2" sql\tests\23_validate_mart_integration.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/23_validate_mart_integration.sql
echo Exit code: %ERRORLEVEL%
```

Actual completion evidence:

```text
NOTICE: PHASE 5.7 INTEGRATED MART RECONCILIATION: PASS
DO
[overall logistics and commercial summaries]
ROLLBACK
Exit code: 0
```

The script uses read-only repeatable-read isolation, exception-based assertions and transaction-local timeouts. It makes no persistent data, schema, index or configuration changes. Do not reset/reload the warehouse to run this test. Do not commit credentials, private source data, raw terminal logs or individual customer/item identifiers.

## 8. Limitations and handoff

- Assertions are specific to Batch 173 and its validated historical populations; future incremental snapshots require an updated baseline and review of eligibility assumptions.
- Seven scenarios are representative rather than an exhaustive enumeration of every possible filter combination. Unknown-member fixture behavior is not a test of deployed views containing newly inserted unknown records.
- No precise integration-test timing or failed execution plan was captured. The timeout is resolved operationally in the supplied revised run, not quantified as a speedup.
- Source completeness, the late-2017 order-composition shift, verified currency and actual receipt-time semantics remain unresolved analytical limitations.
- Python EDA and Power BI/DAX parity have not yet been tested. Preserve separate grains, explicit date roles, additive measures and weighted KPI definitions in subsequent phases.

**Technical conclusion:** Step 5.7 integrated mart acceptance passed. Finalize the revised SQL and this evidence report in Git, then proceed to Step 5.8 documentation and Phase 5 exit-gate review.
