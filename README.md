# ShipSense 360

**Supply Chain Intelligence & Business Analytics Platform**

An industry-oriented data engineering, analytics and business intelligence portfolio project that transforms historical supply chain records into validated descriptive and diagnostic business insights.

![Status](https://img.shields.io/badge/Development-Phase%206%20EDA%20verified-success)
![Python](https://img.shields.io/badge/Python-3.13.13-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18.4-336791)
![Tests](https://img.shields.io/badge/Pre--deployment%20tests-116%20passed-success)
![EDA tests](https://img.shields.io/badge/EDA%20tests-39%2F39%20passed-success)
![KPI reconciliation](https://img.shields.io/badge/SQL--Python%20checks-4853%2F4853%20passed-success)

> **Project status:** Phases 0–4 are verified and committed. Phase 5 SQL analytics and data marts are technically complete and committed. Phase 6 Python EDA technical validation and documentation are complete. Phase 7 Power BI and DAX follows the final local Git checkpoint. Public portfolio release remains restricted pending historical privacy remediation. This is an individual portfolio project, not a production deployment.
>
> **Publication restriction:** Current-file privacy screening and targeted remediation have been completed within the documented review scope. Historical Git commits retain individual-order information. Keep the development repository private until appropriate historical exposure remediation and further publication safety verification are complete.

## Table of Contents

- [Project Overview](#project-overview)
- [Business Objectives](#business-objectives)
- [Dataset](#dataset)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Data Warehouse](#data-warehouse)
- [ETL Pipeline](#etl-pipeline)
- [Verified Results](#verified-results)
- [SQL Analytics and Data Marts](#sql-analytics-and-data-marts)
- [Exploratory Data Analysis](#exploratory-data-analysis)
- [Data Quality and Analytical Rules](#data-quality-and-analytical-rules)
- [Repository Structure](#repository-structure)
- [Getting Started](#getting-started)
- [Testing and Monitoring](#testing-and-monitoring)
- [Documentation](#documentation)
- [Development Roadmap](#development-roadmap)
- [Limitations and Responsible Use](#limitations-and-responsible-use)

## Project Overview

Global retail supply chains generate operational data across orders, products, customer segments, geography, shipping methods and commercial transactions. Reliable decision-making requires these records to be validated, integrated and analysed at the correct level of detail.

ShipSense 360 combines data engineering, dimensional modelling, SQL analytics, descriptive and diagnostic Python analysis, business analysis and business intelligence. It uses historical DataCo records within a fictional business scenario. Under the V3.0 scope, statistical modelling and machine learning are separate future portfolio projects; forecasting, FastAPI and Streamlit are not required for this project.

The implementation prioritizes reproducibility, source-value preservation, transparent business definitions, privacy-aware processing and efficient execution on an 8 GB RAM laptop.

## Business Objectives

- Establish a reliable analytical foundation for order fulfillment and shipping performance.
- Identify order-volume trends, geographical performance differences and shipping-mode risks.
- Evaluate recorded sales, discounts, net amounts, item profits and customer-segment performance.
- Investigate historical order composition, fulfillment patterns and data-quality limitations using descriptive analysis.
- Reconcile business KPIs across PostgreSQL, Python and Power BI under equivalent filter contexts.
- Communicate evidence, limitations and actionable investigation priorities through business reports and Power BI dashboards.

## Dataset

**DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS**

- [Original dataset — Mendeley Data](https://data.mendeley.com/datasets/8gx2fvg2k6/5)
- [Alternative download — Kaggle](https://www.kaggle.com/datasets/shashwatwork/dataco-smart-supply-chain-for-big-data-analysis)

### Verified source characteristics

| Attribute | Value |
|---|---:|
| Original source rows | 180,519 |
| Original columns | 53 |
| Approved staging columns | 31 |
| Unique orders | 65,752 |
| Unique order items | 180,519 |
| Total item quantity | 384,079 |
| Full duplicate source records | 0 |
| Products | 118 |
| Known calendar coverage | 2015-01-01 to 2018-02-06 |
| Source file size | 95,910,149 bytes (91.47 MiB) |
| Source encoding | Latin-1 |

The original dataset is at **order-item grain**: an order may contain several items. Separate order-level and item-level structures prevent duplicated order counts and incorrect aggregation. Calendar coverage includes both order and shipment dates.

### Local data files

| File | Purpose |
|---|---|
| `data/raw/DataCoSupplyChainDataset.csv` | Original source CSV |
| `data/raw/DescriptionDataCoSupplyChain.csv` | Source variable descriptions |
| `data/processed/orders_core.parquet` | Validated order dataset (65,752 × 18) |
| `data/processed/order_items_core.parquet` | Validated item dataset (180,519 × 16) |
| `data/processed/item_outlier_flags.parquet` | Item-level outlier assessment |

The two core datasets have no missing values in the verified snapshot. The Phase 2 six-feature commercial IQR assessment flags 25,789 unique item records; all are retained. Phase 6 extends screening to eight commercial features and flags 30,034 unique item records, also retaining the complete population. These counts describe overlapping screening populations, not additional records or confirmed data errors.

Raw and processed datasets are intentionally excluded from Git. Obtain the dataset from its original provider and comply with its terms. A source fingerprint is used to identify the verified snapshot:

```text
SHA-256: fa6d022ed437155e1a2f0378710602848703c8a7f203f7ff5d77805bf8480aa6
```

## Technology Stack

| Layer | Implemented through Phase 6 technical validation |
|---|---|
| Programming | Python 3.13.13 |
| Development | VS Code, Jupyter Notebook |
| Data manipulation | pandas, NumPy |
| Analytical storage and processing | Parquet, PyArrow, DuckDB |
| Database and SQL | PostgreSQL 18.4, PostgreSQL SQL |
| Database connectivity | psycopg 3 |
| Configuration | python-dotenv, environment variables |
| Descriptive analysis and visualization | pandas, NumPy, Matplotlib |
| Testing | pytest |
| Version control and documentation | Git, GitHub, Markdown, Mermaid |

Python EDA reuses the existing analytical stack. The validated Phase 6 environment uses pandas 3.1.1, NumPy 2.5.4, Matplotlib 3.11.2, psycopg 3.3.9, python-dotenv 1.2.4, ipykernel 7.4.0 and pytest 9.2.0. Power BI and DAX are planned for Phase 7 and are not yet implemented.

## System Architecture

```mermaid
flowchart TD
    A[DataCo source CSV] --> B[Source inspection and SHA-256]
    B --> C[Approved-column PostgreSQL staging]
    B --> D[Batch audit and replay protection]
    C --> E[Core transformation and quality validation]
    R[Phase 2 Parquet reference datasets] --> E
    E --> F[Seven warehouse dimensions]
    F --> G[Order fulfillment fact]
    F --> H[Order item fact]
    G --> H
    G --> I[Independent reconciliation]
    H --> I
    A --> I
    R --> I
    I --> J[Committed PostgreSQL warehouse]
    J --> K[Logistics mart: order grain]
    J --> M[Commercial mart: item grain]
    K --> Q[Validated business SQL and KPI reconciliation]
    M --> Q
    K --> EDA[Python descriptive EDA]
    M --> EDA
    Q --> EDA
    EDA --> V[Validated figures and business insights]
    J -. Planned .-> L[Power BI semantic model and DAX]
    V -. Planned .-> L
```

Solid arrows represent implemented and technically validated Phase 0–6 processing; dotted arrows indicate planned downstream capabilities. Batch audit, transaction control and validation support the implemented loading stages.

## Data Warehouse

The database `shipsense360` implements a **fact constellation** with two fact tables, seven dimensions, six shared conformed dimensions and role-playing order and shipping dates.

| Schema | Responsibility |
|---|---|
| `staging` | Approved raw source values and batch-level staging |
| `audit` | Source checksums, execution status, row counts, timestamps and error categories |
| `warehouse` | Dimensional tables and analytical facts |
| `mart` | 18 standard analytical views: 8 logistics and 10 commercial |

### Fact tables

| Table | Grain | Verified rows |
|---|---|---:|
| `warehouse.fact_order_fulfillment` | One unique source order ID | 65,752 |
| `warehouse.fact_order_item` | One unique source order-item ID | 180,519 |
| **Total facts** | | **246,271** |

The fulfillment fact stores order counts, dates, shipping duration, scheduled days, source late-risk indicators and cancellation flags. The item fact stores product references, quantities, recorded commercial amounts and reported financial rates.

### Dimensions

| Table | Verified rows |
|---|---:|
| `dim_date` | 1,134 |
| `dim_shipping_mode` | 5 |
| `dim_destination` | 3,773 |
| `dim_customer_segment` | 4 |
| `dim_product` | 119 |
| `dim_fulfillment_outcome` | 5 |
| `dim_order_status` | 10 |
| **Total dimension members** | **5,050** |

Each dimension includes one reserved unknown member with surrogate key `0`. Known members have positive surrogate keys. Unexpected unresolved dimension references are rejected; the initial committed load contains no unknown fact references.

Dimension loading uses SCD Type 1 updates while preserving surrogate keys. The item fact inherits its seven shared dimension key columns from the validated parent order and references the parent's unique `order_id`. The additional product dimension is specific to item grain.

## ETL Pipeline

The modular Python ETL workflow is implemented through `src/etl/pipeline.py`.

1. **Extract:** inspect the original CSV, validate its structure and calculate a chunked SHA-256 checksum.
2. **Stage:** preserve all approved raw field values as JSONB in `staging.dataco_raw`, using PostgreSQL COPY and logical source row numbers.
3. **Transform:** parse data types and timestamps, standardize selected categorical fields, consolidate consistent order attributes and derive calendar-day and cancellation indicators.
4. **Validate:** enforce data quality gates, unique identifiers, valid parent relationships and exact Phase 2 core references.
5. **Load dimensions:** resolve business keys, update SCD Type 1 attributes and preserve existing surrogate keys.
6. **Load facts:** insert validated fulfillment facts before item facts. Identical existing records are skipped; conflicting existing records are rejected.
7. **Reconcile:** independently compare original approved values, core data, decoded warehouse attributes and recorded measures; execute existing SQL acceptance tests.
8. **Finalize:** atomically commit warehouse data and successful audit status, or roll back on failure. Save reconciliation evidence and execution logs.

### Reliability and recovery

- Session-level advisory locks prevent overlapping cooperating ETL executions.
- SHA-256 replay detection skips previously successful identical sources.
- A persistent STARTED audit record is created before permanent data loading.
- Data and SUCCEEDED status are committed together; a confirmed pre-commit failure rolls back data and records FAILED separately.
- Explicit interrupted initial-load recovery validates the warehouse state without deleting data.
- Uncertain commit outcomes require investigation rather than automatic failure marking or blind retries.

The default initial-load command is rollback-only. Permanent loading requires the explicit `--commit` option.

## Verified Results

### Permanent local warehouse deployment — 1 December 2026

| Metric | Actual result |
|---|---:|
| Pre-deployment automated regression tests | 116/116 passed |
| Permanent audit batch | 173 — SUCCEEDED |
| Source records | 180,519 |
| Staging records | 180,519 |
| Dimension members | 5,050 |
| Order facts | 65,752 |
| Order item facts | 180,519 |
| Total item quantity | 384,079 |
| Committed reconciliation checks | 27/27 passed |
| Pipeline elapsed duration | 194.46 seconds |
| Audit execution interval | 194.287869 seconds |
| Permanent load exit code | 0 |
| Independent committed verification exit code | 0 |
| Original-checksum replay | SKIPPED |
| New audit batches / facts on replay | 0 / 0 |
| Surrogate key stability | PASS |

The committed load was independently verified from new PostgreSQL connections before and after replay. Source values, dimensions, facts, financial totals and SQL acceptance checks passed. The 116-test baseline was executed before permanent deployment; the committed verification CLI was subsequently exercised separately.

### Financial reconciliation

Observed PostgreSQL totals from the first independent committed-state verification, before checksum replay:

| Measure | Source reference total | Committed PostgreSQL total |
|---|---:|---:|
| Recorded line sales | 36,784,735.0133798420 | 36,784,735.013396829367 |
| Recorded discount amount | 3,730,378.4025925691 | 3,730,378.402592572384 |
| Recorded net amount | 33,054,402.3802166134 | 33,054,402.380228385329 |
| Recorded item profit | 3,966,902.9740503570 | 3,966,902.974050312769 |

All four totals passed the absolute tolerance of `0.0001` source units. Exact numerical row-level comparisons passed separately. Small variations in floating-point SUM results do not establish changes in stored record values. Currency and accounting recognition are not verified.

### Historical incremental-load simulation

The original snapshot was partitioned by order year and loaded into a disposable PostgreSQL database in three committed batches. Each order and all its items remained in the same partition.

| Historical period | New orders | New items | Cumulative items | Dimensions | Duration |
|---|---:|---:|---:|---:|---:|
| 2015 | 20,904 | 62,650 | 62,650 | 2,617 | 44.43 s |
| 2016 | 20,859 | 62,550 | 125,200 | 4,502 | 52.19 s |
| 2017–2018 | 23,989 | 55,319 | 180,519 | 5,050 | 32.67 s |
| **Total** | **65,752** | **180,519** | **180,519** | **5,050** | **129.29 s** |

The complete simulation took 140.27 seconds, including verification overhead. All three batches committed successfully, all three checksum replays were skipped, and cumulative data reconciliation and surrogate-key stability passed. The temporary database was removed without modifying the main warehouse.

This demonstrates historical append-only incremental behavior, not live ingestion, CDC or production incremental recovery. Timings are observed local executions, not controlled performance benchmarks.

## SQL Analytics and Data Marts

Phase 5 uses standard PostgreSQL views over the committed warehouse. The logistics base preserves one row per order; the commercial base preserves one row per item. Each aggregate view is a separate reporting grain. No raw fact-to-fact join is used to calculate order KPIs.

| Layer | Base view | Base rows | Aggregate views |
|---|---|---:|---:|
| Logistics | `mart.vw_logistics_order_base` | 65,752 | 7 |
| Commercial | `mart.vw_commercial_item_base` | 180,519 | 9 |

The [business KPI dictionary](docs/data_dictionary/business_kpi_dictionary.md) defines 17 KPIs, including eligibility, denominators, date roles, units and null semantics. Order date is the default; shipping date is an explicit alternative. Commercial amounts include all recorded items, including cancelled orders and negative recorded profit.

### Verified business reference values — Batch 173

| Metric | Value |
|---|---:|
| Unique orders | 65,752 |
| Eligible fulfillment orders | 62,897 |
| Observed late orders | 36,048 |
| Cancelled orders | 2,855 |
| Observed late fulfillment rate | 57.3127% |
| Cancellation rate | 4.3421% |
| Average actual shipping duration | 3.501518 calendar days |
| Average scheduled duration | 2.935625 calendar days |
| Average signed duration difference | +0.565893 calendar days |
| Order items / quantity | 180,519 / 384,079 |
| Recorded line sales | 36,784,735.01 |
| Recorded discount amount | 3,730,378.40 |
| Recorded net amount | 33,054,402.38 |
| Recorded item profit | 3,966,902.97 |

Amounts above are rounded for display; source currency and accounting recognition are not established. Full-precision financial reconciliation retains the absolute tolerance of `0.0001`. The eligible population excludes cancelled, unknown and conflicting outcomes; unknown and conflicting counts are zero in this snapshot.

### Selected business findings

- First Class has a 100% observed eligible late rate (9,602 / 9,602); Standard Class contributes the most late orders (14,995, about 41.60% of all late orders). Investigate source labels and scheduling definitions rather than asserting causes.
- Fishing is the largest recorded-sales category; the top eight categories account for about 84.86% of recorded line sales. Three products report negative aggregate recorded profit; their small populations require caution.
- Single-item orders increase from 21.36% in September 2017 to 97.00% in October and 100% from November 2017 through January 2018. Monthly composition reconciles in all 37 observed months; the underlying cause and source completeness are unknown.
- Direct order-to-item joins inflate summed order components: 180,519 instead of 65,752. The weighted overall late rate is 57.3127%, not the unweighted mean of the 92 regional-mode rates (66.3584%).

### SQL validation and performance

The business portfolio covers 13 questions across 16 result sets (426 rows, excluding metadata). The integrated acceptance script revision 2 passed all nine assertion blocks and seven representative filter scenarios, with zero relationship mismatches and exit code 0. Six representative queries were benchmarked. A controlled P04 memory experiment reduced median execution time from 265.530 ms to 215.477 ms (18.85%) and eliminated observed temporary spill, with exact result-equivalence assertions. All 26 indexes and 18 standard views were retained; the 16 MiB `work_mem` setting is optional and transaction-local, not a global change.

See the [Phase 5 completion evidence](docs/architecture/phase5_completion.md), [SQL analytics runbook](docs/architecture/sql_analytics_runbook.md), [business analysis](reports/sql_analytics/business_sql_analysis.md), [performance analysis](reports/sql_analytics/sql_performance_analysis.md) and [integrated validation](reports/sql_analytics/mart_integration_validation.md).

## Exploratory Data Analysis

Phase 6 extends the validated PostgreSQL analytical marts using Python, pandas, NumPy and Matplotlib. The extraction workflow uses explicit column projections, controlled batched fetching and a guarded read-only, repeatable-read PostgreSQL transaction. Logistics analysis preserves order grain; commercial analysis preserves order-item grain. SQL–Python reconciliation precedes downstream descriptive analysis.

### Analytical coverage

| Component | Validated result |
|---|---:|
| Total orders | 65,752 |
| Eligible fulfillment orders | 62,897 |
| Order-item records | 180,519 |
| Recorded units | 384,079 |
| Observed order months | 37 |
| Observed shipping months | 38 |
| SQL–Python KPI comparisons | 4,853 |
| Analytical figures | 34 |
| Documented business insights | 28 |

The workflow covers descriptive distributions, shipping-mode and regional fulfillment, commercial portfolio performance, discount bands, negative-profit contributions, temporal changes, order composition, arithmetic sales decomposition, IQR screening and Pearson/Spearman descriptive correlations. No source observations were removed during EDA.

### Selected business findings

- **Fulfillment reliability:** 57.3127% of eligible orders exceeded their scheduled shipping duration. First Class exhibits a 100% late fulfillment rate; Second Class contributes all 4,908 severe late orders; Standard Class contributes the most late orders (14,995). Severe late orders exceed scheduled duration by at least three calendar days.
- **Profitability:** 33,784 item records have negative recorded profit. Negative-profit observations offset 49.4691% of total positive recorded profit. The overall recorded profit-to-net ratio is 12.0011%.
- **Portfolio concentration:** Eight of 118 product groups contribute 84.7233% of recorded sales. Three product groups have negative aggregate recorded profit, but together contain only 36 item records.
- **Temporal performance:** Between September 2017 and January 2018, recorded sales decreased by 71.0039% while order counts increased by 23.2153%. All 6,302 observed orders from November 2017 through January 2018 contain one item record and one recorded unit. The cause of this composition transition is not established.
- **Unusual-value analysis:** Screening eight commercial features flags 30,034 unique item records. Lower-profit-tail observations represent 7.6042% of commercial item records and contribute 84.5644% of absolute negative profit. This concentration is partly related to profit-based flag selection and is not an estimate of recoverable profit.
- **Operational monitoring:** First Class has no IQR-flagged eligible orders despite its 100% late fulfillment rate. Statistical unusual-value screening cannot replace business-defined operational indicators.
- **Descriptive associations:** Recorded net amount and recorded item profit exhibit Pearson correlation 0.1335 and Spearman correlation 0.4413. The difference supports monitoring transaction value and profitability separately; it does not establish causation or predictive performance.

The 28 business insights comprise six logistics, eight commercial, six temporal, four outlier and four correlation insights. The 18 high-priority and 10 medium-priority investigation recommendations are qualitative, not validated risk scores or estimates of intervention effectiveness.

### Reproducibility and validation

| Validation | Actual result |
|---|---|
| Targeted offline EDA tests | 39/39 PASS |
| Fresh-kernel code execution | 38/38 PASS |
| Saved notebook errors | 0 |
| Notebook source integrity | 71 cells compared; zero source changes during EDA rerun |
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Monthly comparisons (included above) | 925/925 PASS |
| Numeric comparisons | 4,814 PASS |
| NULL parity comparisons | 39/39 PASS |
| Numerical tolerance violations | 0 |
| Maximum commercial reconciliation difference | 0.00002358 |
| Analytical figures | 34/34 readable |
| Selected written numerical comparisons | 93/93 PASS |
| Insight component coverage | 224/224 PASS |
| Insight cross-reference coverage | 28/28 PASS |

The final artifact audit compared the regenerated EDA outputs against committed baseline `fb51bc8`. All 474 changed reconciliation rows were restricted to permitted commercial SQL-value and absolute-difference fields; Python values, comparison keys, tolerances and statuses remained stable. The maximum commercial financial difference was 23.58% of the absolute tolerance of `0.0001`. These differences are consistent with floating-point aggregation behavior; the exact aggregation order was not independently measured.

The 34 figures were readable and no figure content changes were reported by Git. The reviewed embedded images matched the recorded image identity fingerprint. Selected evidence checks and image decoding are not exhaustive independent verification of every written or plotted value.

### EDA deliverables

- [Exploratory data analysis notebook](notebooks/eda.ipynb)
- [EDA runbook](docs/architecture/eda_runbook.md)
- [SQL–Python KPI reconciliation](reports/eda/kpi_reconciliation.csv)
- [Analytical figures](reports/eda/figures/)
- [Business insight register](reports/eda/insight_log.md)
- [Consolidated EDA findings](reports/eda/eda_findings.md)
- [Phase 6 completion evidence](docs/architecture/phase6_completion.md)

The EDA notebook and validated business findings provide the reference foundation for Phase 7 Power BI semantic modelling, DAX measure implementation and dashboard validation. All analyses remain descriptive. Statistical inference, regression, forecasting and machine learning are outside the required ShipSense 360 V3.0 scope.

## Data Quality and Analytical Rules

The central core validation gate recorded **54 PASS, 3 WARN, 3 INFO and 0 FAIL**. The broader core validation report contains 60 PASS, 3 WARN, 4 INFO and 0 FAIL, including additional reference checks.

| Finding | Affected records | Treatment |
|---|---:|---|
| Discount differs from sales × reported rate | 10,029 items | Preserve source values |
| Net differs from sales − discount | 1,224 items | Preserve source values |
| Profit differs from net × reported ratio | 65,390 items | Preserve source values |
| Negative item profit | 33,784 items | Retain |
| At least one Phase 2 IQR flag (six features) | 25,789 items | Retain and investigate |
| Calendar-day vs elapsed-day difference | 3,571 orders | Use validated calendar-day definition |

Commercial checks use a `0.01` absolute screening tolerance; findings may overlap and do not establish confirmed source errors. Required missing values, invalid types, non-finite financial values, duplicate item IDs and inconsistent order attributes fail validation rather than being silently corrected.

### Business interpretation

- Count unique orders at fulfillment-fact grain, not item-fact grain. Avoid duplicating order measures through item-level joins.
- Shipping timestamps represent shipment, not confirmed final customer receipt; source timestamps have no verified timezone.
- Late fulfillment rate uses eligible, consistent, non-cancelled orders as its denominator; unknown and conflicting outcomes are excluded. Cancellation rate uses all orders. Non-cancelled orders are not necessarily delivered orders.
- Preserve source delivery-status labels, actual calendar shipping days and signed actual-minus-scheduled differences.
- Aggregate recorded item sales, discounts, net amounts and profits once per item. Do not multiply recorded line sales by quantity again or reconstruct amounts from published rates.
- Product and category IDs are authoritative identifiers within this source: category IDs 13 and 37 both carry the label Electronics and remain distinct.
- Recompute rates and duration averages from additive numerators and eligible denominators. Return NULL for undefined rates; preserve separate date roles and product-filtered distinct-parent membership.

### Source fulfillment distribution

| Source delivery status | Orders |
|---|---:|
| Late delivery | 36,048 |
| Advance shipping | 15,127 |
| Shipping on time | 11,722 |
| Shipping canceled | 2,855 |
| **Total** | **65,752** |

## Repository Structure

Selected implemented files and directories through Phase 6:

```text
shipsense-360/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── config/
│   ├── etl_config.py
│   └── source_columns.py
├── data/
│   ├── raw/                         # Local only
│   └── processed/                   # Local only
├── notebooks/
│   ├── data_profiling.ipynb
│   ├── warehouse_design.ipynb
│   └── eda.ipynb
├── src/
│   ├── ingestion/
│   │   ├── checksum.py
│   │   ├── extract.py
│   │   ├── csv_reader.py
│   │   └── staging_loader.py
│   ├── etl/
│   │   ├── batch_manager.py
│   │   ├── transform.py
│   │   ├── pipeline.py
│   │   ├── recovery.py
│   │   └── incremental.py
│   ├── validation/
│   │   ├── core_validation.py
│   │   ├── reconciliation.py
│   │   └── committed_load.py
│   ├── eda/
│   │   ├── extraction.py
│   │   └── kpi_validation.py
│   └── warehouse/
│       ├── connection.py
│       ├── dimension_loader.py
│       ├── fact_loader.py
│       └── item_fact_loader.py
├── sql/
│   ├── schemas/
│   ├── staging/
│   ├── dimensions/
│   ├── facts/
│   ├── marts/
│   ├── queries/
│   └── tests/
├── docs/
│   ├── business_analysis/
│   ├── architecture/
│   │   ├── warehouse_architecture.md
│   │   ├── etl_architecture.md
│   │   ├── phase5_warehouse_checkpoint.md
│   │   ├── logistics_mart_architecture.md
│   │   ├── commercial_mart_architecture.md
│   │   ├── sql_analytics_runbook.md
│   │   ├── phase5_completion.md
│   │   ├── eda_runbook.md
│   │   └── phase6_completion.md
│   ├── data_dictionary/
│   │   └── business_kpi_dictionary.md
│   └── etl/
│       ├── etl_runbook.md
│       └── phase4_completion.md
├── reports/
│   ├── data_profiling/
│   ├── etl/
│   │   ├── core_validation.csv
│   │   ├── warehouse_reconciliation.csv
│   │   ├── warehouse_reconciliation_dry_run.csv
│   │   └── incremental_load_simulation.csv
│   ├── sql_analytics/
│   │   ├── kpi_reference_baseline.csv
│   │   ├── kpi_contract_validation.md
│   │   ├── logistics_mart_validation.md
│   │   ├── commercial_mart_validation.md
│   │   ├── business_sql_analysis.md
│   │   ├── sql_performance_analysis.md
│   │   └── mart_integration_validation.md
│   └── eda/
│       ├── figures/                  # 34 analytical PNG figures
│       ├── kpi_reconciliation.csv
│       ├── insight_log.md
│       └── eda_findings.md
└── tests/
    ├── test_eda_extraction.py
    └── test_eda_kpis.py
```

## Getting Started

The commands below use Windows CMD and assume the repository has been cloned or downloaded. Run them from the repository root.

### 1. Set up Python

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip check
```

If the virtual environment already exists, activate it without recreating it. The verified development environment uses Python 3.13.13.

### 2. Prepare the local dataset and references

```cmd
if not exist data\raw mkdir data\raw
if not exist data\processed mkdir data\processed
```

Download the original CSV and its variable-description file using the dataset links above, then place them in `data/raw/`. Run `notebooks/data_profiling.ipynb` in the project environment to reproduce the Phase 2 core and outlier-reference Parquet files. Review the notebook's inputs, outputs and validation results before using the ETL pipeline. The historical profiling notebook has undergone targeted publication sanitization but has not been re-executed following those changes. Re-execution may regenerate local path outputs; review and sanitize saved outputs before publication. The initial loader requires these local reference files and the validated source snapshot.

### 3. Configure PostgreSQL

Install PostgreSQL (verified version: 18.4) and configure a local database named `shipsense360` on port `5432`. For a new environment only, create the database before applying schema scripts. Use the provided environment template:

```cmd
if not exist .env copy .env.example .env
```

Edit `.env` locally using the variable names defined in `.env.example`, including your own PostgreSQL credentials. Do not commit the file or print its password. The verified development account is `postgres`; a production deployment should use a dedicated least-privilege account.

### 4. Initialize a fresh empty warehouse

**Skip this section if the warehouse already exists and contains committed data.** For a new database, execute the existing SQL scripts in the following order, with error stopping enabled. The commands require `psql` on PATH; alternatively use the PostgreSQL client to execute the same scripts against the correct database.

```cmd
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/schemas/01_create_schemas.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/staging/02_create_staging_tables.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/dimensions/03_create_dimensions.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/dimensions/04_insert_unknown_members.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/facts/05_create_fact_tables.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/facts/06_create_indexes.sql
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/tests/07_validate_warehouse_structure.sql
```

Stop if any command fails. Script 07 is an empty-warehouse test and must not be run against the populated snapshot. Database-name guards must remain intact.

### 5. Run the initial ETL (fresh empty warehouse only)

```cmd
python -m src.ingestion.extract
python -m src.etl.pipeline
```

The pipeline defaults to dry run, validates the complete snapshot and rolls back. Expected status: `DRY_RUN_SUCCEEDED`. Confirm the report and empty post-run state before authorizing the permanent load. Preserve existing dry-run evidence if applicable.

```cmd
python -m src.etl.pipeline --commit
```

Expected permanent status: `SUCCEEDED`, with all 27 reconciliation checks passing. Batch identifiers and durations vary between environments. Consult the [ETL operations runbook](docs/etl/etl_runbook.md) before recovery or retry operations.

### 6. Verify the existing populated warehouse

For the already deployed local warehouse, do not recreate the schema, reset the database or rerun the initial dry run. Use the committed verifier with the original source, reference files and matching reconciliation report:

```cmd
python -m src.validation.committed_load
```

To intentionally test checksum replay after confirming the expected committed state and stopping competing writers:

```cmd
python -m src.validation.committed_load --verify-replay
```

Expected replay result: `SKIPPED`, zero new audit or fact rows, stable surrogate keys and final verification PASS. The replay option invokes the permanent-mode controller; it is not a generic read-only operation. The verifier is designed for a single successful initial batch.

### 7. Deploy or verify the SQL analytical layer

Follow the [SQL analytics runbook](docs/architecture/sql_analytics_runbook.md) for the dependency-ordered view deployment and acceptance commands. Existing validated marts do not need redeployment. The integrated validation is read-only and specific to the original verified snapshot; do not reset or reload the warehouse to execute it.

### 8. Reproduce the Python EDA (existing validated warehouse)

Follow the [EDA runbook](docs/architecture/eda_runbook.md). Activate the existing virtual environment, confirm dependency integrity and leave the database integration, recovery and incremental test flags disabled. Select the project Python kernel in `notebooks/eda.ipynb`, restart it, then execute all cells in order and save the notebook.

The notebook reads the existing validated marts through guarded read-only transactions. Do not recreate the database, rerun the ETL or redeploy validated marts merely to reproduce EDA. The execution regenerates analytical figures and the KPI reconciliation report.

For the verified snapshot, expect 71 notebook cells (38 code and 33 Markdown), a clean execution sequence of 1–38, zero saved errors, 4,853 successful reconciliation comparisons and 34 analytical PNG figures. See the runbook and completion report for validation details and privacy restrictions. Do not manually edit execution counts or assume byte-identical floating-point results across runs.

## Testing and Monitoring

### Automated testing

The complete pre-deployment regression suite passed all 116 tests, including configuration, extraction, audit transitions, staging, transformation, data quality, dimensions, facts, orchestration, reconciliation, recovery and historical incremental loading.

The final Phase 6 targeted offline suite passed 39 tests (13 extraction and 26 KPI tests) in 2.58 seconds. These results are separate from the historical 116-test pre-deployment baseline. For routine EDA testing against an environment with a populated warehouse, keep database-dependent opt-in tests disabled and run only the targeted modules:

```cmd
set "SHIPSENSE_RUN_DB_TESTS="
set "SHIPSENSE_RUN_RECOVERY_TESTS="
set "SHIPSENSE_RUN_INCREMENTAL_TESTS="
python -m pytest tests/test_eda_extraction.py tests/test_eda_kpis.py -v
```

Do not run the unrestricted full integration suite against the populated warehouse. Some tests are intentionally skipped by default. Do **not** enable these three flags against the populated warehouse: several tests require an empty database, and the temporary clone fixture assumes an empty source database. A separate clean test environment with safe configuration and fixture adaptation is required before another full integration run.

### Standalone SQL acceptance checks

For the original populated snapshot:

```cmd
psql -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -f sql/tests/08_reconcile_warehouse_data.sql
```

This read-only SQL script checks warehouse counts, relationships and aggregate baselines. It complements, but does not replace, exact Python source-to-target verification. For Phase 5, the integrated mart acceptance test is `sql/tests/23_validate_mart_integration.sql` (revision 2). See the SQL runbook for all prerequisite, deployment, query and validation scripts. The completed tests need not be repeated for a documentation-only checkpoint.

### Audit monitoring

```sql
SELECT
    batch_id,
    source_filename,
    status,
    source_row_count,
    staged_row_count,
    started_at,
    finished_at,
    finished_at - started_at AS duration,
    error_message
FROM audit.etl_batch
ORDER BY batch_id DESC;
```

Execution logs are stored locally in `data/processed/etl_logs/`. Aggregate reconciliation evidence is stored in `reports/etl/`. Monitor the audit status and matching report together: report saving happens after the database transaction and can fail even when the database commit succeeds. Never blindly retry after an uncertain commit or report-writing failure.

## Documentation

| Resource | Description |
|---|---|
| [Data profiling notebook](notebooks/data_profiling.ipynb) | Source exploration, quality checks and core references |
| [Warehouse design notebook](notebooks/warehouse_design.ipynb) | Dimensional modelling and database design |
| [Warehouse architecture](docs/architecture/warehouse_architecture.md) | Phase 3 physical model, grain and SQL contracts |
| [ETL architecture](docs/architecture/etl_architecture.md) | Implemented Phase 4 pipeline and transaction design |
| [ETL operations runbook](docs/etl/etl_runbook.md) | Setup, verification, monitoring and safe recovery |
| [Phase 4 completion evidence](docs/etl/phase4_completion.md) | Actual test and deployment results, limitations |
| [Core data dictionary](docs/data_dictionary/core_data_dictionary.csv) | Validated core field definitions |
| [Source-to-target mapping](docs/data_dictionary/source_to_target_mapping.csv) | Original source field mapping |
| [Core-to-warehouse mapping](docs/data_dictionary/core_to_warehouse_mapping.csv) | Warehouse field mapping |
| [Core validation report](reports/etl/core_validation.csv) | Detailed quality results |
| [Dry-run reconciliation report](reports/etl/warehouse_reconciliation_dry_run.csv) | Batch 140 verification evidence |
| [Committed reconciliation report](reports/etl/warehouse_reconciliation.csv) | Batch 173 permanent-load evidence |
| [Incremental simulation report](reports/etl/incremental_load_simulation.csv) | Three committed historical batches and replay results |
| [Phase 5 warehouse checkpoint](docs/architecture/phase5_warehouse_checkpoint.md) | Warehouse readiness |
| [Business KPI dictionary](docs/data_dictionary/business_kpi_dictionary.md) | 17 metric contracts |
| [Logistics mart architecture](docs/architecture/logistics_mart_architecture.md) | Order-grain views |
| [Commercial mart architecture](docs/architecture/commercial_mart_architecture.md) | Item-grain views |
| [KPI baseline](reports/sql_analytics/kpi_reference_baseline.csv) | Historical reference values |
| [KPI validation](reports/sql_analytics/kpi_contract_validation.md) | Metric and edge-case checks |
| [Logistics validation](reports/sql_analytics/logistics_mart_validation.md) | Logistics base and aggregate checks |
| [Commercial validation](reports/sql_analytics/commercial_mart_validation.md) | Commercial base and aggregate checks |
| [SQL analytics runbook](docs/architecture/sql_analytics_runbook.md) | Dependency order, commands and safety |
| [Business SQL analysis](reports/sql_analytics/business_sql_analysis.md) | 13 questions and actual findings |
| [SQL performance analysis](reports/sql_analytics/sql_performance_analysis.md) | Benchmark evidence and tuning decisions |
| [Mart integration validation](reports/sql_analytics/mart_integration_validation.md) | Filter and relationship acceptance |
| [Phase 5 completion evidence](docs/architecture/phase5_completion.md) | Exit-gate evidence and EDA handoff |
| [EDA notebook](notebooks/eda.ipynb) | Reconciled descriptive analysis and visualizations |
| [EDA runbook](docs/architecture/eda_runbook.md) | Analytical methodology, reproducibility and validation |
| [SQL–Python KPI reconciliation](reports/eda/kpi_reconciliation.csv) | 4,853 comparison results |
| [EDA figures](reports/eda/figures/) | 34 analytical visualizations |
| [Business insight register](reports/eda/insight_log.md) | 28 documented insights and limitations |
| [Consolidated EDA findings](reports/eda/eda_findings.md) | Business findings and investigation priorities |
| [Phase 6 completion evidence](docs/architecture/phase6_completion.md) | Technical exit gate, release restriction and Phase 7 handoff |

## Development Roadmap

| Phase | Development area (V3.0) | Status |
|---:|---|---|
| 0 | Environment and GitHub setup | Completed |
| 1 | Business requirements | Completed |
| 2 | Dataset profiling | Completed |
| 3 | Warehouse architecture and dimensional modelling | Completed |
| 4 | ETL development and warehouse population | Verified and committed |
| 5 | SQL analytics and data marts | Technically verified and committed; see completion evidence |
| 6 | Python exploratory data analysis | Technical validation and documentation complete; public release restricted |
| 7 | Power BI and DAX | Next development phase |
| 8 | Testing and validation | Planned |
| 9 | Documentation and portfolio release | Planned; historical privacy remediation required before public release |

Statistical modelling, machine learning, forecasting and separate application deployment are outside the required V3.0 scope.

## Limitations and Responsible Use

- The historical source is not a live supply chain system; simulated incremental loads do not implement live CDC, streaming, deletes or late-arriving updates.
- Shipment dates and source fulfillment labels do not establish confirmed final customer delivery. Geography, source currency and accounting interpretation remain unverified.
- Financial warnings and outlier flags are retained and documented rather than silently corrected.
- Descriptive comparisons do not establish causes or predict outcomes. The late-2017 composition shift and First Class outcome pattern require further investigation. 2018 is a partial annual period; calendar coverage does not establish complete source observations. SQL–Python KPI parity has been validated; DAX–SQL parity remains pending for Phase 7.
- Monitoring currently consists of local audit records, console/file logs and reconciliation reports; scheduling, automated alerting, production access controls and disaster recovery are not implemented or fully tested.
- Local query benchmarks cover six representative queries and three executions per condition, not concurrent production workloads, cold-cache guarantees, end-to-end dashboard latency or peak process memory.
- Raw data, local Parquet files, credentials, virtual environments, temporary partitions and execution logs must remain outside Git. Repository synchronization does not back up PostgreSQL or ignored datasets.
- Current notebook privacy remediation removed transaction-example displays and 20 saved output objects, redacted five local path output cells, and sanitized three Markdown cells. Remaining field-name matches were classified through structural review as metadata or aggregate summaries; the credential candidate was reviewed as a mocked test fixture. The screening found no prohibited current tracked paths or exact current local password matches under the applied rules.
- Historical commits retain individual-order information. Current-file sanitization does not remove earlier commits or previously distributed copies. Public release remains restricted pending appropriate historical remediation and further verification. The review is not exhaustive historical secret detection or comprehensive privacy certification.
- The sanitized historical profiling notebook has not been re-executed; local paths may reappear when historical notebooks are run. Temporary final audit scripts were not retained as repository deliverables.
- EDA read-only, repeatable-read transaction controls do not replace a dedicated least-privilege database account or production-grade access controls.

## Acknowledgements

This individual portfolio project uses the DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS dataset and open-source Python/PostgreSQL tooling. The dataset provider's original publication and applicable terms govern dataset use. The project does not claim affiliation with DataCo or ownership of its source data.

---

**ShipSense 360** — Reproducible supply chain intelligence, from validated historical data to decision support.
