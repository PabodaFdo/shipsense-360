# ShipSense 360 — Phase 5 Completion Evidence and Exit Gate

- **Project:** Supply Chain Intelligence & Business Analytics Platform (V3.0)
- **Evidence date:** 2 December 2026
- **Snapshot:** Original DataCo snapshot, permanent ETL Batch 173
- **Status at preparation:** Steps 5.1–5.7 verified and committed; Step 5.8 final documentation, repository audit and release confirmation pending.

This report consolidates actual supplied local PostgreSQL execution outputs, prior validation reports and Git history. It is not a new independent database execution or repository checkout. The technical evidence is historical and snapshot-specific. The final documentation commit hash is intentionally not assigned in advance.

## 1. Milestones and evidence

| Step | Verified deliverable | Recorded checkpoint |
|---|---|---|
| 5.1 | Warehouse readiness: four schemas, nine warehouse tables, 26 indexes and reconciled Batch 173 | `7300c5b` |
| 5.2 | 17 KPI contracts; baseline and edge-case validation | `8902467` |
| 5.3 | Eight logistics views; exact base and grouped reconciliation | `d5c04cf`, `be9cec7` |
| 5.4 | Ten commercial views; exact base and grouped reconciliation | `281fb12`, `a4d353b` |
| 5.5 | 13 business questions, 16 business result sets, 426 result rows | `080a53b` |
| 5.6 | Six-query benchmark and controlled P04 tuning experiment | `27cd5e1` |
| 5.7 | Revision 2 integration test: nine blocks and seven scenarios PASS, exit code 0 | `da35cfa` (preceded by `cbf02b8` with same message) |
| 5.8 | README scope alignment, SQL runbook, KPI status update, completion report and repository review | Pending final review and commit |

The latest supplied `git status` is clean and reports `main` up to date with `origin/main`; `HEAD`, `origin/main` and `origin/HEAD` point at `da35cfa`. The two integration commits share a message; their individual file changes must be inspected during the final repository audit. Duplicate messages alone are not a failure. No history rewriting is needed.

## 2. Validated analytical architecture

| Layer | Grain / inventory |
|---|---|
| Source and staging | 180,519 source records; 31 approved staging fields |
| Warehouse | Seven dimensions (5,050 members), two facts (65,752 orders and 180,519 items) |
| Logistics mart | One order base + seven aggregate standard views |
| Commercial mart | One item base + nine aggregate standard views |
| Business SQL | 13 descriptive questions; independently aggregated shared grains |

Both facts share six conformed dimensions, including the date dimension in two roles. The product dimension belongs to the item fact. All 18 views are standard views. Unknown key-zero members are retained in each dimension; no unexpected unknown references were observed in this snapshot. Aggregate groups must not be summed across overlapping views.

## 3. Reference KPIs

| KPI | Actual verified value |
|---|---:|
| Total unique orders | 65,752 |
| Eligible non-cancelled orders | 62,897 |
| Observed late orders | 36,048 |
| Cancelled orders | 2,855 |
| Observed on-schedule / early orders | 11,722 / 15,127 |
| Unknown / conflicting outcomes | 0 / 0 |
| Late fulfillment rate | 57.3127% |
| Cancellation rate | 4.3421% |
| On-schedule rate | 18.6368% |
| Early fulfillment rate | 24.0504% |
| Average actual / scheduled calendar days | 3.501518 / 2.935625 |
| Average signed duration difference | +0.565893 days |
| Order items / quantity | 180,519 / 384,079 |
| Recorded line sales | 36,784,735.013398364 |
| Recorded discount amount | 3,730,378.4025927507 |
| Recorded net amount | 33,054,402.38023273 |
| Recorded item profit | 3,966,902.9740503 |

The commercial amounts are the printed final integrated mart totals. All four reconcile to historical source/core references within the established absolute tolerance of 0.0001. The Phase 4 independent source-to-target reconciliation reported 27/27 PASS; Phase 5 references that evidence rather than rereading the original CSV. Full precision is retained in calculations; source currency and accounting recognition are unverified.

## 4. Verified analytical findings

- First Class: 9,602 of 9,602 eligible orders late (100%); Standard Class contributes 14,995 late orders (41.60% of all late orders). Investigate definitions and operational context; do not assert causes.
- Europe reports the largest observed market order volume and recorded line sales. Western Europe has the largest regional late-order volume. Population sizes matter when comparing rates.
- Fishing leads recorded category sales. Top eight categories contribute approximately 84.86% of recorded sales. Three products report negative aggregate recorded item profit, with small item populations.
- The share of single-item orders changes from 21.36% in September 2017 to 97.00% in October and 100% in November 2017–January 2018. All 37 composition checks reconcile; source coverage and the underlying cause remain unknown.
- Direct order-to-item joins would sum 180,519 order components instead of 65,752 and 98,977 late components instead of 36,048. Pre-aggregation at order grain reconciles the totals.
- The correct weighted rate is 57.3127%; the unweighted mean of 92 region-mode rates is 66.3584%, not the global KPI. Category 13 has 1,127 items and 1,113 distinct parent orders; product-filtered order counts require explicit distinct membership.

See the [business SQL report](../../reports/sql_analytics/business_sql_analysis.md) for every question, result structure and interpretation.

## 5. Performance and recovery

Six representative queries produced 24 baseline plans. All 26 indexes were valid and ready; the date and product indexes supported selective filters. Full-history scans were reasonable for the observed workload. The P04 order-composition query spilled its order-level HashAggregate in all three baseline executions.

The controlled A/B experiment measured median execution times of 265.530 ms (4 MiB work_mem) and 215.477 ms (16 MiB), an 18.85% reduction. Observed disk usage fell from 7,352 kB to no reported spill, while target node memory increased from 8,273 to 26,641 kB. Six measured runs and exact result-equivalence assertions completed. Rollback restored 4 MiB. No global settings, warehouse records or indexes were changed. See [performance evidence](../../reports/sql_analytics/sql_performance_analysis.md).

The initial integration test timed out (exit code 3) in a single DO block. Revision 2 separated nine blocks and rewrote relationship checks using materialized projections and full joins. All blocks passed with zero relationship mismatches, seven filter scenarios, rollback and exit code 0. The precise failed plan and elapsed times were not captured; no speedup is asserted for this recovery. See [integration evidence](../../reports/sql_analytics/mart_integration_validation.md).

## 6. Reproducibility and evidence index

| Artifact | Purpose |
|---|---|
| [Warehouse checkpoint](phase5_warehouse_checkpoint.md) | Schema and dependency readiness |
| [KPI dictionary](../data_dictionary/business_kpi_dictionary.md) | Metric definitions and null rules |
| [KPI reference baseline](../../reports/sql_analytics/kpi_reference_baseline.csv) | Verified historical targets |
| [KPI contract validation](../../reports/sql_analytics/kpi_contract_validation.md) | Independent baseline and edge-case evidence |
| [Logistics architecture](logistics_mart_architecture.md) / [validation](../../reports/sql_analytics/logistics_mart_validation.md) | Order grain and summaries |
| [Commercial architecture](commercial_mart_architecture.md) / [validation](../../reports/sql_analytics/commercial_mart_validation.md) | Item grain and summaries |
| [Business SQL analysis](../../reports/sql_analytics/business_sql_analysis.md) | 13 questions and results |
| [SQL performance analysis](../../reports/sql_analytics/sql_performance_analysis.md) | Execution plans and tradeoffs |
| [Integrated mart validation](../../reports/sql_analytics/mart_integration_validation.md) | Cross-mart acceptance and failure resolution |
| [SQL analytics runbook](sql_analytics_runbook.md) | Script sequence, commands and safe reproduction |

## 7. Exit-gate assessment

| V3.0 requirement | Evidence at preparation |
|---|---|
| Both descriptive marts exist | PASS: 18 deployed standard views |
| Representative business queries run | PASS: scripts 19–20 completed, results reviewed |
| KPIs defined and reconciled | PASS: 17 contracts and integrated revision 2 acceptance |
| Key results and limitations documented | Existing reports verified; final consolidated documents prepared |
| Developer can explain SQL decisions | Review grain, weighted denominators, date roles, NULL handling, performance tradeoffs and timeout recovery using the questions below; developer self-assessment pending |
| Git diff, status, privacy and final checkpoint | Pending local review; no final commit claimed |

Review questions: (1) Why are there two facts? (2) How does pre-aggregation prevent fan-out? (3) Why is a weighted rate required? (4) How do date roles and missing outcomes affect denominators? (5) Why retain existing indexes and use optional local memory tuning? (6) How did revision 2 resolve the timeout while preserving checks?

No completed ETL or SQL runtime checks need to be rerun solely for this documentation-only checkpoint. Inspect the staged documentation, relative links, repository inventory and ignored-sensitive paths. A tracked-path check is not a comprehensive secret scan. Any unexpected sensitive file or missing deliverable must be resolved before final publication.

## 8. Limitations and Phase 6 handoff

- Current validation is specific to the original Batch 173 snapshot and representative filters. The earlier 116/116 pytest baseline preceded permanent deployment; it is not a newly executed Phase 5 suite. Full clean-environment end-to-end testing is scheduled in Phase 8.
- Some prior process exit codes and separate terminal notices were not captured (KPI baseline, advanced business SQL and performance experiments); completion outputs, assertions and documented reconciliation are retained. Integrated validation exit code 0 is explicitly supplied.
- No verified source timezone, final customer receipt, source currency, accounting recognition, approved operational targets or causal effects. Financial discrepancies and negative recorded profit are retained. Calendar coverage does not prove source completeness.
- Benchmarks are local descriptive measurements, not production concurrency or Power BI latency guarantees. No global configuration or index changes were adopted.
- Phase 6: use validated warehouse views/extracts, explicit grain and minimized columns; document extraction, reconcile Python aggregates with SQL, investigate the late-2017 shift and unusual fulfillment labels, create reproducible descriptive plots and an evidence-based insight log. No statistical inference, forecasting or ML. Phase 7 DAX parity and dashboard pages remain pending.

**Release condition:** mark Phase 5 fully complete after the developer reviews these documents, confirms the repository and privacy checklist, and provides the final clean synchronized Git checkpoint. Subsequent phases remain unimplemented until their own evidence is verified.
