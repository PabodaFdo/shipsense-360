# ShipSense 360 — Phase 3 Warehouse Architecture

## Scope and evidence

Local PostgreSQL 18.4 on Windows, database `shipsense360`, port 5432. Based on the project plan (sections 4 and 6), Phase 2 core dictionary and the supplied notebook and terminal results. Phase 3 establishes the physical warehouse and tests its pre-load state; Phase 4 implements ingestion, transformation and loading. Phase 5 develops analytical marts and query optimization.

## Architecture

```mermaid
flowchart TD
  A[Original DataCo CSV and dictionary] --> B[Python ingestion and checksum - Phase 4]
  B --> C[staging.dataco_raw - approved source fields]
  B --> D[audit.etl_batch]
  C --> E[Validation and core transformations]
  E --> F[orders_core.parquet]
  E --> G[order_items_core.parquet]
  F --> H[Warehouse - 7 dimensions and 2 facts]
  G --> H
  H --> I[Logistics and commercial marts - Phase 5]
  H --> J[Predictive feature dataset - later phase]
  I --> K[SQL analytics and Power BI]
  J --> L[ML and serving]
```

Original CSV remains unchanged on disk; staging JSONB is an approved-column projection, not a byte-for-byte copy. No sensitive contacts/passwords in staging or warehouse. The raw file and credentials must remain outside public Git commits. Phase 4 must implement the allowlist, SHA-256 capture, batch tracking and replay controls. `mart` is reserved for future objects. `audit.etl_batch` currently records ingestion attempts; additional validation logs are not yet implemented.

## Physical model

Fact constellation (two star schemas with six shared conformed dimensions). Order and shipping dates are two roles of a single calendar dimension. Solid lines below denote FK relationships, not recommended reporting join directions.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_ORDER_FULFILLMENT : order_date
    DIM_DATE ||--o{ FACT_ORDER_FULFILLMENT : shipping_date
    DIM_DATE ||--o{ FACT_ORDER_ITEM : order_date
    DIM_DATE ||--o{ FACT_ORDER_ITEM : shipping_date
    DIM_SHIPPING_MODE ||--o{ FACT_ORDER_FULFILLMENT : mode
    DIM_SHIPPING_MODE ||--o{ FACT_ORDER_ITEM : mode
    DIM_DESTINATION ||--o{ FACT_ORDER_FULFILLMENT : destination
    DIM_DESTINATION ||--o{ FACT_ORDER_ITEM : destination
    DIM_CUSTOMER_SEGMENT ||--o{ FACT_ORDER_FULFILLMENT : segment
    DIM_CUSTOMER_SEGMENT ||--o{ FACT_ORDER_ITEM : segment
    DIM_FULFILLMENT_OUTCOME ||--o{ FACT_ORDER_FULFILLMENT : outcome
    DIM_FULFILLMENT_OUTCOME ||--o{ FACT_ORDER_ITEM : outcome
    DIM_ORDER_STATUS ||--o{ FACT_ORDER_FULFILLMENT : status
    DIM_ORDER_STATUS ||--o{ FACT_ORDER_ITEM : status
    DIM_PRODUCT ||--o{ FACT_ORDER_ITEM : product
    FACT_ORDER_FULFILLMENT ||--o{ FACT_ORDER_ITEM : parent_order_id
    DIM_DATE {
      int date_key PK
      date full_date UK
    }
    DIM_SHIPPING_MODE {
      int shipping_mode_key PK
      text shipping_mode UK
    }
    DIM_DESTINATION {
      int destination_key PK
      text market
      text order_region
      text order_country
      text order_state
      text order_city
    }
    DIM_CUSTOMER_SEGMENT {
      int customer_segment_key PK
      text customer_segment UK
    }
    DIM_PRODUCT {
      int product_key PK
      bigint product_id UK
      text product_name
      bigint category_id
      text category_name
      bigint department_id
      text department_name
    }
    DIM_FULFILLMENT_OUTCOME {
      int fulfillment_outcome_key PK
      text delivery_status_source UK
    }
    DIM_ORDER_STATUS {
      int order_status_key PK
      text order_status_source UK
    }
    FACT_ORDER_FULFILLMENT {
      bigint order_key PK
      bigint order_id UK
      bigint customer_id
      int order_date_key FK
      int shipping_date_key FK
      int shipping_mode_key FK
      int destination_key FK
      int customer_segment_key FK
      int fulfillment_outcome_key FK
      int order_status_key FK
      timestamp order_datetime
      timestamp shipping_datetime
      smallint order_count
      bigint actual_shipping_calendar_days
      bigint scheduled_shipping_days
      bigint shipping_days_difference
      smallint late_delivery_risk_source
      boolean is_shipping_cancelled
    }
    FACT_ORDER_ITEM {
      bigint order_item_key PK
      bigint order_item_id UK
      bigint order_id FK
      int product_key FK
      int order_date_key FK
      int shipping_date_key FK
      int shipping_mode_key FK
      int destination_key FK
      int customer_segment_key FK
      int fulfillment_outcome_key FK
      int order_status_key FK
      bigint quantity
      double recorded_unit_price
      double recorded_line_sales
      double recorded_discount_amount
      double recorded_net_amount
      double recorded_item_profit
      double reported_discount_rate
      double reported_profit_ratio
    }
```

The diagram omits generated calendar attributes for readability; the mapping CSV enumerates all 66 physical columns. `dim_destination` has a composite unique key across its five geographic labels. All actual table names are lowercase in schema `warehouse`. The item parent FK references the fulfillment fact's unique `order_id`, not `order_key`. Do not sum order measures after a detail-level join to items: aggregate to a common grain first. Power BI should use conformed dimensions and deliberate date roles; avoid ambiguous filter paths and a default fact-to-fact reporting relationship.

### Dimension and fact contracts

| Table | Grain | Expected initial load rows |
|---|---|---:|
| dim_date | One calendar date | 1134 |
| dim_shipping_mode | One source mode | 5 |
| dim_destination | One market/region/country/state/city combination | 3773 |
| dim_customer_segment | One segment | 4 |
| dim_product | One product ID | 119 |
| dim_fulfillment_outcome | One source delivery-status label | 5 |
| dim_order_status | One source order-status label | 10 |
| fact_order_fulfillment | One source order ID | 65752 |
| fact_order_item | One source item ID | 180519 |

Dimension counts include one unknown member each (5,050 rows overall). Reserve surrogate key 0. Date unknown has NULL date; product unknown has NULL source IDs and Unknown labels; text dimensions use reserved Unknown labels. Known members get positive identity keys. Unexpected key 0 references in the initial load are errors to investigate; do not silently substitute. Preserve keys across reruns; Type 1 updates are proposed, not yet implemented. Date range 2015-01-01 through 2018-02-06 inclusive, 1,133 known dates; generated calendar attributes, ISO weekday and Saturday/Sunday weekend, not regional holiday calendars. No source timezone is specified. Shipping timestamp is shipment, not confirmed receipt. Category IDs 13 and 37 share Electronics; retain IDs and source names separately. Source geography and taxonomy are not externally verified.

### Measures and reporting rules

- Order count = 1 at order grain. Late-labelled orders 36,048; cancelled 2,855; advance 15,127; on-time 11,722. Proposed late rate uses non-cancelled orders as denominator; cancellation rate uses all orders. Non-cancelled is not confirmed receipt. Do not treat a zero late indicator as successful delivery.
- Actual duration uses calendar days, not elapsed 24-hour intervals. Preserve the signed actual-minus-scheduled difference and original source status labels. Non-cancelled orders form the proposed average shipping duration population.
- Quantity and recorded line sales, discount, net amount and item profit aggregate once per item. Do not multiply recorded line sales by quantity again. Unit prices and published rates are non-additive. Recorded amounts and published rates are retained independently. Negative profit and ratios are permitted. Currency and accounting recognition remain unverified.
- Seven financial fields use DOUBLE PRECISION to preserve source float64 rather than impose decimal rounding. Presentation rounding is separate. The Phase 4 aggregate tolerance proposed here is 0.0001 source units per financial total; validate row-level round-trip values separately. This is a technical tolerance, not an accounting policy.
- Predictive inputs must exclude post-order outcomes, actual shipment timestamps/duration, late labels and other information unavailable at prediction time. Historical outcomes may be labels, not features.

## Verified Phase 3 evidence

User-supplied terminal outputs show PostgreSQL connectivity; creation of database, four schemas, two staging/audit tables and nine warehouse tables; seven valid unknown members and zero repeat inserts; 16 fact FKs; eight supporting fact indexes plus four PK/unique indexes; generated calendar attributes and valid inserts accepted; 17/17 negative tests passed; rollback succeeded. Independently checked final counts: orders=0, items=0, batches=0, staged_records=0, date_members=1. This is pre-ETL evidence, not a populated warehouse. Negative testing is targeted rather than exhaustive; index performance has not been benchmarked.

## Source reconciliation baselines

| Measure | Source total |
|---|---:|
| quantity | 384079 |
| recorded_line_sales | 36784735.0133798420 |
| recorded_discount_amount | 3730378.4025925691 |
| recorded_net_amount | 33054402.3802166134 |
| recorded_item_profit | 3966902.9740503570 |

## Deployment order

1. Create database `shipsense360` if absent (administrative connection).
2. `sql/schemas/01_create_schemas.sql`
3. `sql/staging/02_create_staging_tables.sql`
4. `sql/dimensions/03_create_dimensions.sql`
5. `sql/dimensions/04_insert_unknown_members.sql`
6. `sql/facts/05_create_fact_tables.sql`
7. `sql/facts/06_create_indexes.sql`
8. `sql/tests/07_validate_warehouse_structure.sql` (empty Phase 3 database only; synthetic rows rolled back).
9. Phase 4: load dimensions, then fulfillment fact, then item fact. `sql/tests/08_reconcile_warehouse_data.sql` is a proposed read-only initial-load acceptance script; do not run against the empty warehouse expecting a pass.

Run scripts with `psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f <path>`. Never store the password in source control. Local superuser use is for setup only; use least-privilege credentials for ETL as appropriate.

## Remaining work and boundaries

Phase 4: implement approved-column staging, audit lifecycle, idempotent loads, core joins, dimension lookups, row-level source/target comparisons, baseline reconciliation and batch logging. Ensure item shared keys agree with parent order keys and timestamps agree with date roles. The parent-order FK alone does not ensure shared-key consistency. Actual data loading and reconciliation remain pending. Phase 5: views, marts, analytical queries and EXPLAIN ANALYZE on populated data. No claim of performance improvement or production readiness is made.
