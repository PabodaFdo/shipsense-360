# ShipSense 360 — ETL Operations Runbook

## 1. Current deployment and prerequisites

The local `shipsense360` warehouse already contains the successful initial snapshot (Batch 173, 1 December 2026). Do not reset it, recreate schema objects or rerun empty-warehouse integration tests against it. The following commands are Windows CMD commands, executed from the repository root.

```cmd
.venv\Scripts\activate
python --version
python -m pip check
```

For a fresh environment only: create a virtual environment if needed, install `requirements.txt`, configure a local `.env` using `.env.example`, and obtain the original DataCo CSV and verified Phase 2 Parquet files. Never commit database passwords, `.env`, raw/processed datasets, temporary partitions or raw execution logs. The source filename, SHA-256 and prerequisites are documented in the [ETL architecture](../architecture/etl_architecture.md).

If building a new empty database, use the existing Phase 3 deployment order (schemas 01, staging 02, dimensions 03–04, facts 05–06, empty-state validation 07) as documented in `docs/architecture/warehouse_architecture.md`. Do not execute script 07 against the populated database. Do not modify database-name safeguards to force tests to run.

## 2. Routine read-only checks (current populated warehouse)

```cmd
set "SHIPSENSE_RUN_DB_TESTS="
set "SHIPSENSE_RUN_RECOVERY_TESTS="
set "SHIPSENSE_RUN_INCREMENTAL_TESTS="
python -m src.ingestion.extract
python -m src.validation.committed_load
```

The committed verifier checks the audit row, exact staged values, dimensions, facts, quantity, financial totals, SQL acceptance and the saved reconciliation report. It expects one successful initial batch and the full original snapshot. It is not a general validator for future incremental production loads.

To verify the replay path intentionally, with the original source unchanged and no competing writers:

```cmd
python -m src.validation.committed_load --verify-replay
```

Expected replay status: SKIPPED, zero new audit or fact rows, stable keys and final verification PASS. This option invokes the permanent-mode controller, which should skip the matching successful source. Do not use it as a general read-only command on an unknown database state.

Optional standalone SQL check (if `psql` is available on PATH):

```cmd
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/tests/08_reconcile_warehouse_data.sql
```

The SQL script is read-only and validates the original snapshot's counts, relationships and aggregate baselines. It does not replace exact Python source-to-target comparisons.

## 3. Initial load procedure (fresh empty warehouse only)

**Already performed on the current database.** The commands below document reproducibility; do not run them as a new initial load on Batch 173's populated warehouse.

1. Verify the database name, unknown-only dimensions, zero staging/fact rows and no unresolved STARTED batches using `ensure_initial_warehouse_state()` and `ensure_no_unfinished_batches()` in `src.etl.pipeline`. Check audit history and source checksum before proceeding.
2. Run `python -m src.etl.pipeline` for a complete dry run; expect DRY_RUN_SUCCEEDED and a rollback. Preserve the dry-run reconciliation report separately before a permanent execution.
3. Once acceptance checks pass, explicitly authorize permanent loading with `--commit`.

```cmd
if not exist data\processed\etl_logs mkdir data\processed\etl_logs
python -u -m src.etl.pipeline --commit > data\processed\etl_logs\initial_load.log 2>&1
echo Exit code: %ERRORLEVEL%
type data\processed\etl_logs\initial_load.log
```

The successful CLI generates `reports/etl/warehouse_reconciliation.csv`. A dry run report has `DRY_RUN_SUCCEEDED`; a permanent report has `SUCCEEDED`. The archived initial dry-run report is `reports/etl/warehouse_reconciliation_dry_run.csv`. Confirm that the report batch ID and status match the execution under review.

For a successful first load, independently verify the committed state and replay:

```cmd
python -u -m src.validation.committed_load --verify-replay > data\processed\etl_logs\committed_verification.log 2>&1
echo Exit code: %ERRORLEVEL%
type data\processed\etl_logs\committed_verification.log
```

## 4. Operational monitoring

Inspect batch status and durations from PostgreSQL:

```sql
SELECT batch_id, source_filename, source_sha256, status,
       source_row_count, staged_row_count, started_at, finished_at,
       finished_at - started_at AS duration, error_message
FROM audit.etl_batch
ORDER BY batch_id DESC;
```

Current expected state: one SUCCEEDED audit row (173), 180,519 staged records, 5,050 dimension rows, 65,752 order facts and 180,519 item facts. Quantity sums to 384,079. See the completion report for the measured financial totals and check evidence.

| Outcome | Operator action |
|---|---|
| SUCCEEDED | Verify committed data and matching reconciliation report. |
| DRY_RUN_SUCCEEDED | Confirm original database state is unchanged; report is dry-run evidence only. |
| SKIPPED | Confirm a matching successful checksum; use independent committed checks to detect any later manual changes. |
| FAILED | Review sanitized error category, local logs and data/audit state. Retry only after confirming safe state. |
| STARTED without active pipeline | Investigate interruption and commit outcome; do not assume failure. |
| Exit code 1 | Inspect audit and database before retrying; a final commit may be uncertain. |
| Exit code 2 | Database transaction may already have succeeded, but report saving failed. Investigate without reloading data. |
| Exit code 130 | Interrupted process; inspect audit and data before further action. |

No scheduling or alerting system is configured. Audit timestamps and redirected logs are local monitoring evidence. The CSV report is overwritten by a later successful CLI run; archive prior evidence when needed. A failed run may leave an earlier report present.

## 5. Safe initial-batch recovery

Use this procedure only for a genuinely interrupted initial load, not for successful Batch 173. Confirm no active writer or successful initial load, identify the exact STARTED batch, inspect logs and database state, and verify empty staging/facts and unknown-only dimensions. The recovery function acquires the shared session lock and checks those preconditions itself.

```cmd
python -m src.etl.recovery --help
```

The explicit recovery invocation is `python -m src.etl.recovery --batch-id BATCH_ID --apply`, replacing `BATCH_ID` with the investigated integer ID. Do not execute the placeholder literally. Recovery preserves audit history and marks the selected batch FAILED; it does not delete data. If the state is uncertain or already populated, stop and investigate rather than deleting rows, truncating tables or forcing an audit status change.

## 6. Regression testing after deployment

The last complete verified baseline is 116 tests passed before permanent loading, including real committed recovery and full historical incremental simulation. The committed verification module was subsequently exercised directly (both commands exit 0); it was not included in those 116 tests.

The following default suite excludes opt-in DB tests when the three variables are cleared:

```cmd
set "SHIPSENSE_RUN_DB_TESTS="
set "SHIPSENSE_RUN_RECOVERY_TESTS="
set "SHIPSENSE_RUN_INCREMENTAL_TESTS="
python -m pytest tests -v
```

Do not enable `SHIPSENSE_RUN_DB_TESTS`, `SHIPSENSE_RUN_RECOVERY_TESTS` or `SHIPSENSE_RUN_INCREMENTAL_TESTS` against the populated warehouse. Several existing tests assume an empty database, and the disposable-clone fixture specifically requires an empty source database. A separate clean test environment and safe configuration/fixture adaptation are required before re-enabling these tests; merely changing `.env` to another database name may be rejected by the current configuration guard. Do not bypass that guard or reset the deployed warehouse to obtain a passing suite.

For historical evidence, the pre-deployment full suite was executed with all three variables set to 1 using `python -m pytest tests -v -s`. The isolated recovery and incremental databases were removed after testing. Temporary partition CSVs contain approved source records and must not be published.

## 7. Repository and local data protection

Keep code, SQL, tests, documentation and aggregate validation reports under Git. Review staged content for sensitive data before pushing. Keep `.env`, `.venv/`, `data/raw/`, `data/processed/`, logs and temporary datasets untracked. A GitHub push is not a database backup or a backup of ignored local files. Preserve the original source, verified Parquet references and database separately using an appropriate local backup process; no backup or restore test has been verified in Phase 4.
