# ShipSense 360 — SQL Analytics Runbook

**Scope:** V3.0, Phase 5 | **Reference:** Batch 173 | **Environment:** PostgreSQL 18.4, Windows CMD

This guide consolidates existing scripts. It does not introduce new database objects or change the validated business KPI contracts. See the [KPI dictionary](../data_dictionary/business_kpi_dictionary.md), [logistics architecture](logistics_mart_architecture.md), [commercial architecture](commercial_mart_architecture.md) and [completion evidence](phase5_completion.md).

## 1. Preconditions and safety

Run from the repository root. The target database is `shipsense360`, port 5432. Enter your local password only at the psql prompt; do not place credentials in commands, files or reports. Use the [ETL runbook](../etl/etl_runbook.md) for source setup, initial warehouse loading and recovery. The warehouse must already have a successful validated load before deploying the marts.

The historical acceptance baselines refer to 65,752 orders, 180,519 items, 384,079 units and the original Batch 173 audit metadata. A fresh reproduction may have a different batch ID even with identical data; review snapshot-specific assertions explicitly before reuse. Do not change audit records to satisfy a test. Do not reset the populated warehouse or run script 07 (empty-warehouse test). No deployment or test rerun is required for a documentation-only review of the existing verified snapshot.

## 2. Script catalogue and dependency order

| Script (relative to repository root) | Function | Effect |
|---|---|---|
| `sql/queries/09_kpi_reference_baseline.sql` | Independent KPI reference | Read-only |
| `sql/tests/10_validate_kpi_contracts.sql` | KPI edge cases and mode rollups | Read-only |
| `sql/marts/11_create_logistics_order_base.sql` | Logistics base view | View DDL |
| `sql/tests/12_validate_logistics_order_base.sql` | Exact order coverage and KPI checks | Read-only |
| `sql/marts/13_create_logistics_kpi_views.sql` | Seven logistics summaries | View DDL |
| `sql/tests/14_validate_logistics_kpi_views.sql` | All logistics summary groups | Read-only |
| `sql/marts/15_create_commercial_item_base.sql` | Commercial item view | View DDL |
| `sql/tests/16_validate_commercial_item_base.sql` | Exact item coverage and six KPIs | Read-only |
| `sql/marts/17_create_commercial_kpi_views.sql` | Nine commercial summaries | View DDL |
| `sql/tests/18_validate_commercial_kpi_views.sql` | All commercial summary groups | Read-only |
| `sql/queries/19_business_logistics_queries.sql` | BQ-01–06 and shared-grain checks | Read-only |
| `sql/queries/20_business_commercial_queries.sql` | BQ-07–13 and composition diagnostic | Read-only |
| `sql/queries/21_sql_performance_baseline.sql` | Six benchmark queries, 24 plans | Read-only |
| `sql/queries/22_sql_performance_experiment.sql` | Controlled P04 memory experiment | Read-only; local settings |
| `sql/tests/23_validate_mart_integration.sql` | Integrated acceptance, revision 2 | Read-only |

The order above is suitable for reproducing the analytical layer after a validated initial load. Scripts 09–10 provide a baseline; each base view precedes its aggregate views and tests. Benchmarks 21–22 are optional when only reproducing correctness. Stop and inspect any failure before continuing. Use `echo Exit code: %ERRORLEVEL%` immediately after each psql command. Nonzero status is not acceptance.

## 3. Deployment commands (only when the mart views are absent)

Use these in sequence after the prerequisite baseline checks; run the matching tests between steps using the command pattern below. Skip DDL if the existing validated views are already deployed.

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/11_create_logistics_order_base.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/13_create_logistics_kpi_views.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/15_create_commercial_item_base.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/marts/17_create_commercial_kpi_views.sql
```

Example acceptance command (substitute each relevant test path from the catalogue):

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/12_validate_logistics_order_base.sql
echo Exit code: %ERRORLEVEL%
```

## 4. Query and verification examples

Inspect inventory without modifying the database:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) AS total_views, COUNT(*) FILTER (WHERE viewname LIKE 'vw_logistics_%') AS logistics_views, COUNT(*) FILTER (WHERE viewname LIKE 'vw_commercial_%') AS commercial_views FROM pg_views WHERE schemaname = 'mart';"
```

Expected counts are 18, 8 and 10. For reproducing business results, save the outputs outside Git:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/19_business_logistics_queries.sql -o "%TEMP%\shipsense360_business_queries_19.txt"
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/20_business_commercial_queries.sql -o "%TEMP%\shipsense360_business_queries_20.txt"
```

Script 19 verifies shared grouping keys before joins; script 20 supplies rankings, cumulative totals, period comparisons and composition diagnostics. Read the [business findings](../../reports/sql_analytics/business_sql_analysis.md) for expected outputs and limitations.

Integrated acceptance (original verified snapshot):

```cmd
findstr /C:"Revision 2" sql\tests\23_validate_mart_integration.sql
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -x -f sql/tests/23_validate_mart_integration.sql
echo Exit code: %ERRORLEVEL%
```

Expected: nine validation blocks, seven filter scenarios, final `PHASE 5.7 INTEGRATED MART RECONCILIATION: PASS`, `ROLLBACK`, exit code 0. Use revision 2, not the original single-block implementation. The tests are read-only; failure does not justify resetting or reloading the warehouse. See [integration evidence](../../reports/sql_analytics/mart_integration_validation.md).

## 5. Analytical contracts and handoff

- Use `vw_logistics_order_base` at order grain and `vw_commercial_item_base` at item grain. For shared summaries, aggregate independently and verify join keys are unique and compatible before combining. For product-filtered orders, use distinct parent membership rather than item counts.
- Preserve all recorded commercial item values; do not assume currency, recognized revenue or verified accounting profit. Do not multiply recorded line sales by quantity.
- Default to order date; use shipping date deliberately as a separate role. Keep missing comparison periods NULL. The observed annual 2018 period is incomplete.
- Recompute rates and averages from additive components, not unweighted subgroup averages. Exclude cancelled, unknown and conflicting outcomes from eligible fulfillment metrics; cancellation rate uses all orders. Zero denominator means NULL.
- Preserve category identifiers as well as names. Six shared dimensions with seven foreign-key roles are conformed across both facts; product is item-specific.
- Retain 26 indexes and standard views. The [performance report](../../reports/sql_analytics/sql_performance_analysis.md) documents the optional 16 MiB transaction-local P04 experiment and its trade-off; no global tuning is required.
- Phase 6 should extract only required columns at explicit grains, omit customer identifiers, reconcile representative Python aggregates to the SQL baseline and investigate the late-2017 composition shift without causal claims. Phase 7 should preserve these contracts in DAX and validate equivalent filter contexts.
