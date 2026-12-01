# ShipSense 360 — Phase 4 Completion Evidence

**Verification date:** 1 December 2026  
**Technical status:** Complete for the local initial-load ETL scope.  
**Repository release:** Documentation and Git release verification are pending at the time of this report.

Results below are drawn from supplied local Windows CMD execution outputs, including the final initial-load and committed verification logs. They are not results of a new execution performed while writing this document.

## 1. Acceptance milestones

| Step | Deliverable | Verified evidence |
|---|---|---|
| 4.1 | Repository and dependency review | Python virtual environment, dependencies and repository checks |
| 4.2 | Secure connection configuration | 10 configuration tests and PostgreSQL connectivity |
| 4.3 | Source inspection | 10 extraction tests; SHA-256 matched source |
| 4.4 | Batch lifecycle | 9 audit tests |
| 4.5 | Approved-column staging | 13 staging tests; 180,519 rows reconciled |
| 4.6 | Reusable transformation | 10 transformation tests; exact Phase 2 reference comparison |
| 4.7 | Core quality gates | 12 tests; broader report 67 checks, no failures |
| 4.8 | Dimension loading | 9 tests; 5,050 rows, stable known keys |
| 4.9 | Order fulfillment facts | 7 tests; 65,752 rows, repeat load and rollback passed |
| 4.10 | Order item facts | 12 tests; 180,519 rows, exact values and repeat load passed |
| 4.11 | Orchestration | 8 tests; full dry run succeeded in 159.75 s |
| 4.12 | Source-to-target reconciliation | 9 tests; 27 checks passed, dry-run Batch 140 |
| 4.13 | Idempotency and recovery | 2 isolated real-transaction tests covering multiple scenarios |
| 4.14 | Historical incremental simulation | 5 tests including full-source simulation, all 3 batches succeeded |
| 4.15A | Permanent loading and committed verification | Batch 173 SUCCEEDED; 27/27 checks; replay SKIPPED |
| 4.15B | Documentation and release | Documentation prepared; local placement, commit and push verification pending |

Automated baseline: **116 passed in 149.64 seconds**, before permanent deployment. The later committed-load verification was a separate direct CLI check, not an additional pytest test. Both permanent-load and committed-verification commands returned exit code 0. No further full integration suite was run against the populated main database.

## 2. Committed audit and monitoring evidence

| Attribute | Observed value |
|---|---|
| Database | `shipsense360` |
| Batch ID | 173 |
| Source filename | DataCoSupplyChainDataset.csv |
| Source size | 95,910,149 bytes |
| SHA-256 | `fa6d022ed437155e1a2f0378710602848703c8a7f203f7ff5d77805bf8480aa6` |
| Status | SUCCEEDED |
| Source / staged count | 180519 / 180519 |
| Started | 2026-12-01 12:54:55.530156 Asia/Colombo |
| Finished | 2026-12-01 12:58:09.818025 Asia/Colombo |
| Audit duration | 194.287869 s |
| Pipeline elapsed duration | 194.46 s |
| Error message | NULL |
| Committed reconciliation report | 27 PASS, 0 FAIL |
| Replay | SKIPPED; zero new audit batches, order facts and item facts |

The audit elapsed interval and pipeline elapsed timer measure different scopes. The successful source checksum and audit history remained unchanged after replay.

## 3. Committed record counts

| Object | Rows |
|---|---:|
| Audit batch | 1 |
| Staging | 180519 |
| Date dimension | 1134 |
| Shipping mode dimension | 5 |
| Destination dimension | 3773 |
| Customer segment dimension | 4 |
| Product dimension | 119 |
| Fulfillment outcome dimension | 5 |
| Order status dimension | 10 |
| **Total dimensions** | **5050** |
| Order fulfillment fact | 65752 |
| Order item fact | 180519 |
| **Total facts** | **246271** |
| Total item quantity | 384079 |

All seven reserved unknown dimension members were retained, and the initial-load acceptance checks rejected any unexpected unknown fact references. Exact raw-to-staging values, decoded order attributes, item values and parent/shared keys passed.

## 4. Financial reconciliation

The following observed totals come from the first independent committed-state verification, before checksum replay. All passed the 0.0001 absolute tolerance; exact row-level numerical comparisons also passed. Displayed source units are not a verified currency.

| Measure | Source baseline | Observed committed total |
|---|---:|---:|
| recorded_line_sales | 36784735.0133798420 | 36784735.013396829367 |
| recorded_discount_amount | 3730378.4025925691 | 3730378.402592572384 |
| recorded_net_amount | 33054402.3802166134 | 33054402.380228385329 |
| recorded_item_profit | 3966902.9740503570 | 3966902.974050312769 |

After replay, all four aggregates passed again. Minor floating-point SUM differences across executions do not imply changed row values; exact row-level values and stable identifiers were independently checked.

## 5. Quality findings retained for analysis

The pipeline's core gate logged 54 PASS, 3 WARN, 3 INFO and 0 FAIL. The broader `reports/etl/core_validation.csv` report includes additional reference checks: 60 PASS, 3 WARN, 4 INFO, 0 FAIL. The independent warehouse report contains 27 PASS checks; these are grouped checks, not the count of all internal SQL/Python assertions.

| Warning / information | Affected records | Handling |
|---|---:|---|
| Discount differs from sales × reported rate | 10029 items | Preserve recorded values |
| Net differs from sales − discount | 1224 items | Preserve recorded values |
| Profit differs from net × reported ratio | 65390 items | Preserve recorded values |
| Negative item profits | 33784 items | Retain |
| Negative profit ratios | 33784 items | Retain |
| Calendar versus elapsed-day differences | 3571 orders | Use calendar-day definition |
| At least one IQR outlier flag | 25789 items | Retain; not confirmed errors |

Commercial warnings use 0.01 absolute screening tolerance. They are not necessarily mutually exclusive. Do not silently repair them or interpret the affected counts as distinct confirmed erroneous records.

## 6. Historical incremental simulation

These were committed batches in an isolated temporary database, **not** the audit history of the main warehouse.

| Period | Isolated batch ID | Orders | Items | Cumulative orders | Cumulative items | Dimensions | Duration (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2015 | 166 | 20904 | 62650 | 20904 | 62650 | 2617 | 44.428 |
| 2016 | 167 | 20859 | 62550 | 41763 | 125200 | 4502 | 52.187 |
| 2017–2018 | 168 | 23989 | 55319 | 65752 | 180519 | 5050 | 32.665 |

All three committed batches SUCCEEDED, all three replays SKIPPED, and final cumulative reconciliation passed. Simulation duration: 140.27 s, including overhead beyond batch loading. The temporary database was removed, and the main database remained empty before the final initial load. Do not interpret this single incremental timing versus the 194.46 s full initial-load timing as a controlled performance comparison; verification paths differ.

Recovery testing separately verified real session advisory locks, rollback after injected failure, persistent FAILED audit records, interrupted STARTED detection, explicit recovery, successful committed retry and replay, plus stable dimension/fact keys. A real power/network outage and uncertain commit recovery were not simulated end-to-end; commit uncertainty was covered by mocked tests.

## 7. Evidence and artifacts

| Repository or local path | Evidence |
|---|---|
| `reports/etl/core_validation.csv` | Core validation and warnings |
| `reports/etl/warehouse_reconciliation_dry_run.csv` | Archived dry-run Batch 140, 27 PASS |
| `reports/etl/warehouse_reconciliation.csv` | Permanent Batch 173, 27 PASS |
| `reports/etl/incremental_load_simulation.csv` | Isolated three-batch simulation and replay |
| `tests/` | Verified pre-deployment suite |
| `sql/tests/08_reconcile_warehouse_data.sql` | Existing SQL acceptance tests, preserved unchanged |
| `data/processed/etl_logs/initial_load.log` | Local committed-load execution log, ignored by Git |
| `data/processed/etl_logs/committed_verification.log` | Local committed verification and replay log, ignored by Git |

## 8. Scope and remaining risks

The local initial-load technical requirements in project plan sections 5.2–5.3 are verified, with analytical marts explicitly deferred to Phase 5. Missing required values and invalid records fail closed rather than being automatically imputed. Incremental behavior is a historical append-only simulation, not a production live pipeline. No claim is made of production readiness, security certification, automated scheduling, CDC, streaming, full disaster recovery, automated alerting or benchmarked peak RAM. Existing opt-in integration tests require a clean isolated environment after deployment; their fixtures and configuration need adaptation before future full-suite runs. Report writes are not atomic with database commits; partial failed reports are not persisted. Local administrative credentials are not a least-privilege production design. Git release and database backup/restore verification are separate tasks.
