# ShipSense 360 — ETL Architecture

**Phase:** 4 — ETL development  
**Technical verification:** 1 December 2026  
**Scope:** Local PostgreSQL initial snapshot, with a separately verified historical incremental simulation.

This document describes the implemented Phase 4 data flow and supersedes the *pending ETL* statements in the historical Phase 3 warehouse design document. It does not replace the physical schema or its mapping contracts. Analytical marts remain Phase 5 work.

## 1. Environment and source contract

- Windows, VS Code, Python 3.13.13 in `.venv`, PostgreSQL 18.4 on localhost:5432, database `shipsense360`.
- pandas, NumPy, PyArrow, psycopg 3, python-dotenv and pytest; dependency specification in `requirements.txt`.
- Source: `data/raw/DataCoSupplyChainDataset.csv`, Latin-1 CSV, 95,910,149 bytes, 180,519 item-grain rows, 53 columns.
- SHA-256: `fa6d022ed437155e1a2f0378710602848703c8a7f203f7ff5d77805bf8480aa6`.
- Phase 2 references: `data/processed/orders_core.parquet` (65,752 × 18), `data/processed/order_items_core.parquet` (180,519 × 16), and `data/processed/item_outlier_flags.parquet`.
- Database settings are read from local `.env` and environment variables; `.env.example` is a template, not a credential store. Keep raw and processed data, secrets and local logs outside Git.

## 2. Data flow

```mermaid
flowchart TD
    A[Original DataCo CSV] --> B[Source inspection and SHA-256]
    B --> C[Session advisory lock and checksum lookup]
    C --> D[Audit batch STARTED]
    D --> E[Approved-column staging via COPY]
    E --> F[Core transformation and quality gate]
    R[Phase 2 Parquet references] --> F
    F --> G[Seven dimensions: SCD Type 1]
    G --> H[Order fulfillment fact]
    H --> I[Order item fact]
    I --> J[Independent source-to-target reconciliation]
    A --> J
    R --> J
    J --> K[Atomic data and SUCCEEDED commit]
    J --> L[Dry-run rollback or failure rollback]
    K --> M[Committed read-only verification]
    K --> N[Phase 5 analytical marts - pending]
```

Staging is a 31-column allowlisted projection of source values, not a byte-for-byte copy. `staging.dataco_raw` stores raw strings as JSONB, keyed by `(batch_id, source_row_number)`. Original source files remain unchanged. The loader checks file identity, header shape, logical row sequence, payload keys and counts. A separate CSV reader verifies all approved values against staging.

## 3. Module responsibilities

| Module | Responsibility |
|---|---|
| `config/etl_config.py` | Secure configuration, source and processed paths, database guard |
| `config/source_columns.py` | Explicit approved columns, source encoding and baseline sizes |
| `src/warehouse/connection.py` | PostgreSQL connection with caller-controlled transactions |
| `src/ingestion/checksum.py`, `extract.py` | Chunked SHA-256 and source metadata |
| `src/ingestion/csv_reader.py`, `staging_loader.py` | Validated chunk extraction, JSONB COPY and staging checks |
| `src/etl/batch_manager.py` | Batch creation, checksum lookup and status transitions |
| `src/etl/transform.py` | Typed, validated order and item datasets |
| `src/validation/core_validation.py` | Blocking quality gates, warnings, baseline and outlier checks |
| `src/warehouse/dimension_loader.py` | SCD Type 1 dimensions, calendar extension and key lookup |
| `src/warehouse/fact_loader.py` | Bulk fulfillment facts and reusable insert-only fact loading |
| `src/warehouse/item_fact_loader.py` | Item facts with validated parent keys and exact values |
| `src/validation/reconciliation.py` | Independent raw/core/warehouse comparison, SQL acceptance and CSV report |
| `src/etl/pipeline.py` | Initial-load orchestration, locking, audit, transaction control and logging |
| `src/etl/recovery.py` | Explicit safe recovery of interrupted initial-load audit records |
| `src/etl/incremental.py` | Isolated historical append-only simulation |
| `src/validation/committed_load.py` | Read-only committed state checks and optional checksum replay |

All module paths are relative to the project root; the abbreviated ingestion filenames refer to `src/ingestion/`.

## 4. Transformation and quality contracts

Parse source values to typed columns, standardize selected categorical whitespace and timestamps, consolidate consistent order attributes, derive calendar-day difference and cancellation flag, retain unique item identifiers and validate parent coverage. Reject missing required values, invalid data types, non-finite financial values, conflicting order attributes and duplicate item IDs rather than silently imputing or discarding records. The verified snapshot has no missing core values or full duplicate source rows. Preserve product names and source financial values; do not reconstruct commercial amounts from rates. The 25,789 IQR-flagged items remain in the dataset.

The core quality gate has 54 PASS, 3 WARN, 3 INFO and 0 FAIL for the full source. The broader core report includes reference and outlier checks (60 PASS, 3 WARN, 4 INFO). Commercial screening uses 0.01 source units; aggregate reconciliation uses 0.0001 absolute tolerance. Exact numerical row-level comparisons are separate from aggregate comparisons.

## 5. Warehouse model and loading contract

| Object | Grain / role | Committed rows |
|---|---|---:|
| `audit.etl_batch` | Ingestion attempt | 1 |
| `staging.dataco_raw` | Source item per batch | 180519 |
| `warehouse.dim_date` | Calendar date | 1134 |
| `warehouse.dim_shipping_mode` | Shipping mode | 5 |
| `warehouse.dim_destination` | Market/region/country/state/city combination | 3773 |
| `warehouse.dim_customer_segment` | Customer segment | 4 |
| `warehouse.dim_product` | Product ID | 119 |
| `warehouse.dim_fulfillment_outcome` | Source delivery-status label | 5 |
| `warehouse.dim_order_status` | Source order-status label | 10 |
| `warehouse.fact_order_fulfillment` | One unique `order_id` | 65752 |
| `warehouse.fact_order_item` | One unique `order_item_id` | 180519 |

Dimensions total 5,050 including seven reserved key-0 unknown members; facts total 246,271. The physical model is a fact constellation with six shared dimensions and two roles of the date dimension (seven shared FK columns). Product is an additional item-grain dimension. Known dimension keys are positive; unexpected unresolved lookups are rejected. Item shared keys are inherited from the validated parent order, not independently guessed. The parent FK references fulfillment `order_id`, not its surrogate `order_key`.

SCD Type 1 dimension upserts preserve existing surrogate keys. The calendar is continuous from 2015-01-01 through 2018-02-06, with generated calendar attributes; unknown dates and product source IDs use NULL. Product identity uses `product_id`; category IDs 13 and 37 both have the name Electronics and remain distinct. The generic fact loader uses a temporary COPY table, a unique business key, insert-on-conflict-do-nothing and exact incoming-to-target comparison. Identical existing facts are skipped; conflicting historical facts cause rejection and rollback, not overwrite. Surrogate key gaps after rollback or conflicts are normal; identity values need not be contiguous.

## 6. Transaction, replay and recovery

The initial-load pipeline defaults to dry run. In permanent mode it first acquires a session advisory lock, rejects unresolved STARTED batches, checks for a successful matching SHA-256 and checks the initial warehouse state before a new load.

1. Persist a STARTED audit record in its own transaction.
2. In one data transaction, stage, transform, validate, load dimensions, load order facts, load item facts, reconcile and transition the audit row to SUCCEEDED.
3. Commit the data and success status together; on a confirmed failure before final commit, roll back data and persist FAILED separately. An unconfirmed final commit requires investigation, not automatic FAILED marking.
4. Close the connection to release the session lock. The dry run instead rolls back all data and its audit record; the generated batch ID is not a committed audit row.
5. The CLI saves the reconciliation CSV after the database outcome. The report is not atomic with the database commit; exit code 2 can mean report-writing failure after a successful commit.

Recovery acquires the same advisory lock, checks the requested STARTED batch and verifies no successful initial load and an empty staging/fact state with unknown-only dimensions. It changes the audit state to FAILED without truncating or deleting data. Session advisory locks protect cooperating pipeline processes only; they do not prevent manual SQL changes.

## 7. Independent acceptance and monitoring

The reconciliation layer compares original approved CSV fields to staged values, audit checksum and metadata, exact Phase 2 core data, outlier reference integrity, dimension attributes and calendar, decoded order values, item identifiers and financial values, parent and shared-key consistency, aggregate totals and the original Phase 3 SQL acceptance block. Only the known DO block of the SQL script executes inside the ETL transaction; the script's standalone BEGIN/COMMIT wrapper is excluded.

Batch 173 committed on 2026-12-01. All 27 report checks passed. A new read-only session verified persisted data, then checksum replay returned SKIPPED, and a subsequent read-only session confirmed unchanged values, audit history and keys. Monitoring uses `audit.etl_batch`, timestamped console logs redirected to ignored local files, and summary CSV reports. No live alerting or external monitoring system is implemented.

## 8. Boundaries

Historical simulation partitions orders by year (2015, 2016, 2017–2018), commits three batches in a disposable database and checks final full-source equivalence and replay. It is not CDC, streaming or a production incremental loader. Its audit transaction is simpler than the permanent initial-load controller. The initial-load pipeline and recovery routine intentionally reject unexpected populated state; the committed verifier expects exactly one successful initial batch. General post-load recovery, live corrections, least-privilege deployment, backup/restore testing, peak-memory benchmarking, persistent failed-check reports and production scheduling remain outside the verified scope.

See [ETL runbook](../etl/etl_runbook.md), [Phase 4 completion evidence](../etl/phase4_completion.md) and [Phase 5 handoff](../handoffs/phase5_handoff.md).
