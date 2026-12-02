\# ShipSense 360 — Phase 5 Warehouse Readiness Checkpoint



\## 1. Checkpoint Overview



\- Project: ShipSense 360 — Supply Chain Intelligence \& Business Analytics Platform

\- Project specification: Version 3.0

\- Phase: 5 — SQL Analytics and Data Marts

\- Step: 5.1 — Repository and Warehouse Checkpoint

\- Review date: 2 December 2026

\- Technical verification status: PASS



The purpose of this checkpoint is to confirm that the existing dimensional warehouse provides a reliable analytical foundation for logistics and commercial data mart development.



The inspection was performed using non-destructive repository commands, PostgreSQL metadata queries, read-only transactions and the existing initial-snapshot reconciliation script.



\## 2. Repository Verification



| Attribute | Verified Result |

|---|---|

| Branch | main |

| Phase 4 commit | f8f1924 |

| Phase 4 commit message | feat: complete Phase 4 ETL pipeline and warehouse validation |

| Working tree at inspection | Clean |

| Local commits ahead | 0 |

| Local commits behind | 0 |

| Remote synchronization | PASS |

| Existing tracked SQL scripts | 8 |

| Existing mart SQL scripts | 0 |

| Phase 4 documentation | Tracked |

| ETL reconciliation reports | Tracked |



The Phase 4 implementation and release checkpoint were verified successfully.



The inspected protected paths contained no tracked raw datasets, processed datasets, environment credentials or internal handoff documents. This was a current tracked-path inspection, not a complete Git history security audit.



\## 3. PostgreSQL Environment



| Attribute | Verified Result |

|---|---|

| Database | shipsense360 |

| PostgreSQL version | 18.4 |

| Inspection isolation level | REPEATABLE READ |

| Transaction mode | READ ONLY |

| Existing application schemas | 4 |

| Existing application tables | 11 |

| Warehouse tables | 9 |

| Physical warehouse columns | 66 |

| Existing mart tables and views | 0 |



The inspected schemas are audit, staging, warehouse and mart.



The mart schema exists and is available for analytical view development.



\## 4. Warehouse Physical Schema



| Table | Physical Columns | Verified Rows |

|---|---:|---:|

| dim\_date | 8 | 1134 |

| dim\_shipping\_mode | 2 | 5 |

| dim\_destination | 6 | 3773 |

| dim\_customer\_segment | 2 | 4 |

| dim\_product | 7 | 119 |

| dim\_fulfillment\_outcome | 2 | 5 |

| dim\_order\_status | 2 | 10 |

| fact\_order\_fulfillment | 18 | 65752 |

| fact\_order\_item | 19 | 180519 |

| Total | 66 | 251321 |



Actual column names, data types, nullability, identity attributes and generated-column attributes were inspected through PostgreSQL metadata.



The warehouse contains seven dimensions and two fact tables.



\### Fact Grain



\- fact\_order\_fulfillment: One row per unique source order ID.

\- fact\_order\_item: One row per unique source order-item ID.



Order-level and item-level measures must remain separated to prevent join fan-out and incorrect aggregation.



\## 5. Constraints and Indexes



| Component | Verified Count |

|---|---:|

| Primary keys | 9 |

| Foreign keys | 16 |

| Unique constraints | 9 |

| Unvalidated constraints | 0 |

| Constraint-backed indexes | 18 |

| Explicit supporting indexes | 8 |

| Total physical warehouse indexes | 26 |



All observed warehouse constraints were validated.



Existing indexes are retained. Additional indexes will only be considered during SQL performance optimization using actual query execution plans.



\## 6. ETL and Reconciliation Status



| Metric | Verified Result |

|---|---|

| Permanent batch ID | 173 |

| Batch status | SUCCEEDED |

| Source records | 180519 |

| Staging records | 180519 |

| Total dimension members | 5050 |

| Unique orders | 65752 |

| Unique order items | 180519 |

| Total item quantity | 384079 |

| Pre-deployment automated tests | 116 passed |

| Phase 4 independent reconciliation | 27 checks passed |

| Phase 5 initial-snapshot SQL reconciliation | PASS in two executions |



The existing SQL acceptance script was reused:



`sql/tests/08\_reconcile\_warehouse\_data.sql`



The script verified dimension counts, reserved unknown members, fact grain, quantity, financial totals, parent-order consistency, shared dimension keys, date roles and source fulfillment outcomes.



No unexpected unknown dimension references were detected.



\## 7. Financial Reconciliation



| Measure | Source Reference | Latest Observed PostgreSQL Total |

|---|---:|---:|

| Recorded line sales | 36784735.013379842 | 36784735.01340458 |

| Recorded discount amount | 3730378.4025925691 | 3730378.4025927023 |

| Recorded net amount | 33054402.3802166134 | 33054402.380243767 |

| Recorded item profit | 3966902.974050357 | 3966902.9740504 |



All financial aggregates passed the absolute reconciliation tolerance of 0.0001 source units.



Minor floating-point aggregation differences were observed across executions. These differences do not establish changes in stored record values.



Financial measures must not be interpreted as verified accounting revenue or profit in a known currency.



\## 8. Fulfillment Outcome Verification



| Source Outcome | Orders | Cancelled | Source Late Indicator |

|---|---:|---|---:|

| Advance shipping | 15127 | No | 0 |

| Late delivery | 36048 | No | 1 |

| Shipping canceled | 2855 | Yes | 0 |

| Shipping on time | 11722 | No | 0 |

| Total | 65752 | | |



No unknown or conflicting source outcome and indicator combinations were observed in the verified snapshot.



\### Shipping Duration Comparison



| Source Outcome | Above Scheduled | Equal Scheduled | Below Scheduled |

|---|---:|---:|---:|

| Advance shipping | 0 | 0 | 15127 |

| Late delivery | 36048 | 0 | 0 |

| Shipping canceled | 1650 | 545 | 660 |

| Shipping on time | 0 | 11722 | 0 |



Cancelled orders may contain positive actual-minus-scheduled shipping duration differences.



Therefore, a positive shipping duration difference alone must not determine observed late-fulfillment classification across the complete order population.



\## 9. Preliminary KPI Reference Values



The following values are derived from verified order counts and are subject to formal KPI documentation in Step 5.2.



| Metric | Reference Value |

|---|---:|

| Total unique orders | 65752 |

| Eligible non-cancelled orders | 62897 |

| Observed late-fulfillment orders | 36048 |

| Cancelled orders | 2855 |

| Observed late-fulfillment rate | 57.31% |

| Cancellation rate | 4.34% |



The proposed observed late-fulfillment rate denominator consists of eligible non-cancelled orders with known and consistent fulfillment outcomes.



The cancellation rate denominator consists of all unique orders.



\## 10. Historical Date Coverage



| Attribute | Verified Value |

|---|---|

| First order date | 2015-01-01 |

| Last order date | 2018-01-31 |

| First shipping date | 2015-01-03 |

| Last shipping date | 2018-02-06 |

| Invalid timestamp sequences | 0 |



Order-date and shipping-date reporting must remain distinguishable.



The year 2018 is not a complete reporting year. February 2018 shipping records represent a partial month.



The source shipment timestamp does not establish confirmed final customer delivery, and the original timestamp timezone remains unspecified.



\## 11. Analytical Design Decisions



\- Build the Logistics Performance Mart using the order-level fulfillment fact.

\- Build the Commercial Intelligence Mart using the order-item fact.

\- Use existing conformed dimensions and validated relationships.

\- Preserve source financial amounts and fulfillment labels.

\- Define KPI eligibility, exclusions and denominator rules before implementing analytical views.

\- Use safe division and retain aggregation components for correct rollups.

\- Prefer standard PostgreSQL views before considering materialized views.

\- Avoid exposing unnecessary customer identifiers in analytical marts.

\- Keep statistical modelling, machine learning, forecasting and predictive marts outside the current project scope.



\## 12. Reproducibility



Repository inspection commands:



```cmd

git status

git log -5 --oneline --decorate

git fetch origin

git rev-list --left-right --count HEAD...origin/main

tree sql /F /A

git ls-files -- sql

```



Physical metadata was inspected using information\_schema.schemata, information\_schema.columns, pg\_catalog.pg\_class, pg\_catalog.pg\_namespace, pg\_catalog.pg\_constraint and pg\_indexes.



Existing warehouse acceptance checks can be reproduced using:



```cmd

psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON\_ERROR\_STOP=1 -f sql/tests/08\_reconcile\_warehouse\_data.sql

```



This script applies to the original validated initial-load snapshot. It must not be treated as a generic acceptance test for future expanded datasets without updating its baseline expectations.



\## 13. Limitations



\- The checkpoint confirms metadata, aggregate and relationship consistency; it is not a new exhaustive source-to-target row-level comparison.

\- No analytical mart views have been implemented at this checkpoint.

\- SQL query performance has not yet been benchmarked systematically.

\- Source currency, accounting recognition and confirmed final delivery remain unverified.

\- Existing database integration tests requiring an empty warehouse must not be enabled against the populated main database.

\- The existing README requires alignment with the revised Version 3.0 project scope.



\## 14. Checkpoint Conclusion



The existing PostgreSQL warehouse is technically ready for descriptive and diagnostic SQL analytics.



No blocking schema, constraint, grain, relationship, outcome or financial reconciliation issues were identified during the checkpoint.



The next implementation task is Step 5.2 — Business KPI Definitions.



Existing warehouse tables and committed ETL data must be preserved.

