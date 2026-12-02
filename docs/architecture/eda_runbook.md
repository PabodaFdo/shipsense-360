\# ShipSense 360 — Python EDA Runbook



\## 1. Document Overview



| Property | Value |

|---|---|

| Project | ShipSense 360 |

| Project version | V3.0 |

| Phase | Phase 6 — Python Exploratory Data Analysis |

| Document version | 1.0 |

| Validation date | 2026-12-02 |

| Historical reference batch | 173 |

| Document scope | Warehouse extraction and KPI reconciliation |

| Technical validation status | Passed |



\## 2. Purpose



This runbook describes the reproducible Python analytical

workflow for ShipSense 360.



The workflow extracts validated PostgreSQL analytical marts,

preserves their original analytical grains, independently

calculates business KPIs, and reconciles the Python results

against historical and live SQL references.



Successful reconciliation is required before downstream

business exploratory data analysis.



Statistical inference, predictive modelling, forecasting,

and machine learning are outside the V3.0 project scope.



\## 3. Validated Environment



| Component | Validated version |

|---|---|

| Operating system | Windows 11 |

| Python | 3.13.13 |

| PostgreSQL | 18.4 |

| pandas | 3.1.1 |

| NumPy | 2.5.4 |

| Matplotlib | 3.11.2 |

| psycopg | 3.3.9 |

| pytest | 9.2.0 |



The existing project virtual environment and dependency

configuration are reused.



Database credentials are loaded through the existing

configuration module. Credentials must not be embedded

in notebook cells, source code, reports, or Git commits.



\## 4. Analytical Architecture



The EDA workflow uses two validated analytical base views:



| Source view | Analytical grain | Rows | Extracted columns |

|---|---|---:|---:|

| mart.vw\_logistics\_order\_base | One row per order | 65,752 | 38 |

| mart.vw\_commercial\_item\_base | One row per order item | 180,519 | 37 |



The commercial population contains 65,752 distinct

parent orders and 384,079 recorded units.



The two datasets remain separate throughout KPI calculation.



Order-level measures must not be calculated directly

from an expanded order-to-item join.



\## 5. Implementation Components



| File | Responsibility |

|---|---|

| src/eda/extraction.py | Read-only warehouse extraction |

| src/eda/kpi\_validation.py | Independent KPI calculations and reconciliation |

| notebooks/eda.ipynb | Integrated analytical workflow |

| tests/test\_eda\_extraction.py | Extraction and transaction safety tests |

| tests/test\_eda\_kpis.py | Synthetic KPI regression tests |

| reports/eda/kpi\_reconciliation.csv | Aggregate reconciliation evidence |



The implementation reuses the existing warehouse

connection and configuration modules.



No additional dependencies or warehouse schema changes

are required for this workflow.



\## 6. Database Extraction Safety



The extraction workflow enforces:



\- The expected shipsense360 database.

\- Read-only transaction mode.

\- Repeatable-read transaction isolation.

\- A statement timeout of 120 seconds.

\- A lock timeout of 5 seconds.

\- An EDA-specific application name.

\- Explicit column projections.

\- Batched result retrieval.

\- Transaction rollback and connection closure.



The base datasets and all live SQL reference results

are retrieved within one consistent transaction snapshot.



Read-only transaction controls reduce accidental

modification risks but do not replace least-privilege

database permissions.



\## 7. Analytical Data Types



The notebook normalizes the following date columns:



\- order\_date

\- shipping\_date

\- order\_month\_start

\- shipping\_month\_start



Eligible shipping-duration measures use pandas nullable

Int64 types to preserve integer and missing-value semantics.



Financial measures retain their extracted float64

representation.



No records are removed during data type normalization.



Initial measured DataFrame memory usage:



| Dataset | Before (MiB) | After (MiB) |

|---|---:|---:|

| Logistics | 31.80 | 23.97 |

| Commercial | 95.18 | 73.14 |

| Combined | 126.98 | 97.11 |



The approximate combined reduction was 23.52%.



These measurements represent retained DataFrame memory,

not peak process memory consumption.



\## 8. Business KPI Contracts



The Python implementation follows the existing Phase 5

Business KPI Dictionary.



The reconciliation inventory includes 25 measures:



\- 19 logistics measures, including supporting components.

\- 6 commercial measures.



These measures cover the 17 established business KPI

contracts and their supporting reconciliation components.



Logistics eligibility is calculated independently using

source outcome labels, cancellation indicators, late-risk

indicators, and shipping-duration differences.



The classification precedence is:



1\. Unknown or reserved outcomes.

2\. Conflicting source indicators.

3\. Consistent cancellations.

4\. Conflicting shipping-duration signs.

5\. Eligible fulfillment outcomes.



Cancellation counts use all orders as their denominator.



Late, early, and on-schedule fulfillment rates use

eligible orders as their denominator.



Commercial measures include all recorded item amounts,

including items associated with cancelled orders.



Recorded financial amounts are not reconstructed from

reported rates or multiplied by quantity again.



Negative recorded profits are retained.



Financial amounts are expressed in unverified source

units. No currency or accounting recognition is assumed.



\## 9. Numerical Reconciliation Rules



| Measure type | Validation rule |

|---|---|

| Counts | Exact equality |

| Quantities | Exact equality |

| Duration sums | Exact equality |

| Percentage rates | Four decimal places |

| Duration averages | Six decimal places |

| Financial sums | Absolute tolerance of 0.0001 |

| Undefined values | NULL-safe comparison |



Decimal arithmetic and ROUND\_HALF\_UP are used to match

the established PostgreSQL reference precision.



Commercial amounts are aggregated using math.fsum

to reduce floating-point summation error.



Relative financial tolerances are not used.



Undefined metrics must remain NULL rather than zero.



\## 10. Reconciliation Coverage



The integrated workflow validates:



1\. Thirteen row-level logistics components.

2\. Nineteen shared cross-mart attributes.

3\. Twenty-five historical overall KPI measures.

4\. Twenty-five live overall KPI measures.

5\. Fourteen grouped SQL aggregate views.

6\. Seven representative filter scenarios.



\### Grouped View Coverage



| Domain | Grouped views | Group instances | Comparisons |

|---|---:|---:|---:|

| Logistics | 6 | 164 | 3,116 |

| Commercial | 8 | 252 | 1,512 |

| Total | 14 | 416 | 4,628 |



\### Representative Filter Scenarios



| Scenario | Description |

|---|---|

| S01 | All recorded history |

| S02 | September 2017 order month |

| S03 | February 2018 shipping month |

| S04 | Europe, Standard Class, and order year 2017 |

| S05 | Cancelled orders |

| S06 | Unknown fulfillment outcomes |

| S07 | Empty population |



Order-date and shipping-date filters represent separate

business date roles.



Parent-order membership propagates order-level filters

to the commercial item population without duplicating

item records.



\## 11. Verified Results



| Validation layer | Comparisons | Failures |

|---|---:|---:|

| Logistics row-level components | 854,776 | 0 |

| Cross-mart shared attributes | 3,429,861 | 0 |

| Historical overall KPIs | 25 | 0 |

| Live overall KPIs | 25 | 0 |

| Grouped KPIs | 4,628 | 0 |

| Representative filter KPIs | 175 | 0 |

| Total comparison events | 4,289,490 | 0 |



Comparison events represent validation operations

across multiple analytical layers. They do not represent

unique records or automated test cases.



\### Automated Regression Tests



| Test module | Passed | Failed |

|---|---:|---:|

| test\_eda\_extraction.py | 13 | 0 |

| test\_eda\_kpis.py | 26 | 0 |

| Total | 39 | 0 |



Combined test execution completed in 1.33 seconds

with process exit code 0.



\### Integrated Notebook Execution



| Measurement | Observed result |

|---|---|

| Total cells | 12 |

| Markdown cells | 6 |

| Code cells | 6 |

| Execution counts | 1, 2, 3, 4, 5, 6 |

| Error outputs | 0 |

| Extraction and reference retrieval | 6.318 seconds |

| KPI reconciliation | 3.423 seconds |

| Acceptance gate | True |



Execution timings are observations from the validated run

and are not formal performance benchmarks.



\## 12. Reconciliation Evidence Report



Output:



reports/eda/kpi\_reconciliation.csv



The report contains 4,853 aggregate reconciliation rows

and 10 columns.



| Scope | Rows |

|---|---:|

| historical\_overall | 25 |

| live\_overall | 25 |

| live\_grouped | 4,628 |

| live\_filter | 175 |

| Total | 4,853 |



All reconciliation rows passed.



The composite report key consists of:



\- scope

\- context

\- group\_key

\- domain

\- metric



No duplicate composite keys were detected.



The report preserves SQL and Python values, absolute

differences, applicable tolerances, and validation status.



Individual order identifiers, order-item identifiers,

and customer identifiers are excluded from the intended

published reconciliation evidence.



\## 13. Reproduction Procedure



From the project root, activate the existing environment:



&#x20;   .venv\\Scripts\\activate.bat



Confirm dependency consistency:



&#x20;   python -m pip check



Disable optional database integration test flags:



&#x20;   set "SHIPSENSE\_RUN\_DB\_TESTS="

&#x20;   set "SHIPSENSE\_RUN\_RECOVERY\_TESTS="

&#x20;   set "SHIPSENSE\_RUN\_INCREMENTAL\_TESTS="



Run the targeted EDA regression suite:



&#x20;   python -m pytest tests/test\_eda\_extraction.py tests/test\_eda\_kpis.py -q



Expected result:



&#x20;   39 passed



Open notebooks/eda.ipynb using the project virtual

environment kernel.



Restart the kernel, clear previous outputs, execute

all notebook cells sequentially, and save the notebook.



Expected final result:



&#x20;   RECONCILIATION\_PASSED: True

&#x20;   PHASE 6.3 INTEGRATED SQL-PYTHON RECONCILIATION: PASS



Verify the generated reconciliation report:



&#x20;   python -c "import pandas as pd; df=pd.read\_csv('reports/eda/kpi\_reconciliation.csv',dtype=str,keep\_default\_na=False); print(df.shape); print(df.groupby(\['scope','status']).size())"



Expected report shape:



&#x20;   (4853, 10)



This reproduction procedure does not require rerunning

the ETL pipeline or redeploying the SQL marts.



\## 14. Failure Handling



If extraction fails, verify the database configuration,

connection availability, required mart views, and

transaction safeguards.



If population validation fails, investigate analytical

grain, source coverage, and snapshot changes.



If KPI reconciliation fails, inspect the affected metric,

group, filter context, and calculation contract.



Do not increase financial tolerances or alter expected

values merely to obtain a passing result.



Do not proceed with downstream analysis when the

reconciliation acceptance gate is false.



A previously generated CSV report does not demonstrate

that the current notebook execution has passed.



Always verify the latest execution and report evidence.



\## 15. Privacy and Repository Controls



Publish only approved analytical code, documentation,

aggregate validation reports, and reviewed notebook outputs.



Do not publish:



\- Database credentials or environment secrets.

\- Raw or processed warehouse datasets.

\- Customer-level personal information.

\- Individual order or order-item record outputs.

\- Temporary diagnostic scripts or sensitive logs.



Review notebook source, metadata, and saved outputs

before committing changes.



Use explicit Git staging paths to avoid accidentally

including unrelated or sensitive artifacts.



\## 16. Known Limitations



The workflow is validated against the historical

Batch 173 reference population and its observed

analytical values.



Fixed population counts and comparison inventories

must be reviewed before accepting a different snapshot.



The current reconciliation report does not independently

record database transaction identifiers or ETL audit

lineage for the live snapshot.



A dedicated least-privilege analytical database account

has not yet been implemented.



The automated EDA suite does not establish complete

source-code coverage or full-platform regression coverage.



The notebook acceptance flag represents analytical

execution state rather than an independent security control.



The dataset contains previously documented source

limitations, including unverified financial units and

differences between calendar-day and elapsed-time concepts.



No statistical inference or causal conclusions are made.



\## 17. Downstream Analytical Gate



Before starting descriptive business analysis, verify:



\- Successful sequential notebook execution.

\- Zero reconciliation failures.

\- A valid aggregate reconciliation report.

\- RECONCILIATION\_PASSED is True.



All subsequent analytical sections must preserve

validated business definitions and analytical grains.



The next implementation milestone is Phase 6.4:

Descriptive Statistics and Distributions.



This runbook will be extended as subsequent Phase 6

analytical capabilities are implemented.

