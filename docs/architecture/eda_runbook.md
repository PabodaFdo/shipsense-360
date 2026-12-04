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



Cancellation rates use all orders as their denominator.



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


## 18. Descriptive Statistics and Distribution Analysis

### 18.1 Implementation Status

| Property | Value |
|---|---|
| Milestone | Phase 6.4 |
| Validation date | 2026-12-02 |
| Numerical variables analyzed | 11 |
| Logistics analytical population | 62,897 eligible orders |
| Commercial analytical population | 180,519 order items |
| Generated figures | 7 |
| Notebook validation | Passed |

This milestone extends the reconciled analytical workflow
with descriptive numerical statistics, frequency
distributions, financial histograms, and business
contribution analysis.

The historical extraction and reconciliation results
documented in the preceding sections remain unchanged.

### 18.2 Analytical Population Rules

Shipping-duration analysis includes eligible orders only.

The 2,855 non-eligible orders remain in the original
logistics dataset.

Commercial analysis includes all recorded order items,
including items associated with cancelled orders.

Negative-profit records and extreme financial observations
are retained.

No source records are deleted, modified, capped, or
winsorized.

### 18.3 Descriptive Statistical Methodology

Three logistics variables and eight commercial variables
are summarized.

The descriptive measures include:

- Observation count and missing-value count.
- Arithmetic mean and median.
- Standard deviation using ddof=1.
- Minimum and maximum.
- First and ninety-ninth percentiles.
- First and third quartiles.
- Interquartile range and observed range.

Percentiles use linear interpolation.

Identifiers and dimension keys are excluded from
numerical descriptive statistics.

### 18.4 Logistics Descriptive Results

| Measure | Mean | Median | Standard deviation |
|---|---:|---:|---:|
| Actual shipping days | 3.501518 | 3 | 1.623744 |
| Scheduled shipping days | 2.935625 | 4 | 1.373760 |
| Signed duration difference | 0.565893 | 1 | 1.493803 |

All shipping durations are expressed in calendar days.

The actual shipping duration ranges from zero to six days.
The signed duration difference ranges from minus two to
positive four days.

These measures do not establish confirmed final customer
receipt times.

### 18.5 Fulfillment Delay Severity

| Measure | Observed value |
|---|---:|
| Eligible orders | 62,897 |
| Early orders | 15,127 |
| On-schedule orders | 11,722 |
| Late orders | 36,048 |
| Total positive delay days | 58,330 |
| Absolute early days | 22,737 |
| Net signed difference days | 35,593 |
| Average delay among late orders | 1.6181 |

| Days late | Orders | Share of late orders (%) | Positive delay days |
|---|---:|---:|---:|
| 1 | 21,130 | 58.6163 | 21,130 |
| 2 | 10,010 | 27.7685 | 20,020 |
| 3 | 2,452 | 6.8020 | 7,356 |
| 4 | 2,456 | 6.8131 | 9,824 |

One-day and two-day delays account for 86.3848% of late
orders and approximately 70.55% of accumulated positive
delay days.

Three-day and four-day delays account for approximately
29.45% of accumulated positive delay days despite
representing only 13.6152% of late orders.

Delay frequency and severity should therefore be
considered separately when prioritizing operational
investigations.

### 18.6 Commercial Quantity Contribution

| Item group | Item records | Recorded units | Unit contribution (%) |
|---|---:|---:|---:|
| Single-unit | 99,134 | 99,134 | 25.8108 |
| Multi-unit | 81,385 | 284,945 | 74.1892 |
| Total | 180,519 | 384,079 | 100.0000 |

Single-unit records represent 54.9161% of all item
records but contribute only 25.8108% of recorded units.

Multi-unit records contribute approximately 74.19%
of recorded unit volume.

Item-level quantity must not be confused with the total
quantity or number of items within an order.

### 18.7 Commercial Profit Decomposition

| Profit classification | Items | Share of items (%) |
|---|---:|---:|
| Negative | 33,784 | 18.7149 |
| Zero | 1,177 | 0.6520 |
| Positive | 145,558 | 80.6331 |

| Recorded profit measure | Source amount units |
|---|---:|
| Positive recorded profit | 7,850,450.319819 |
| Negative recorded profit | -3,883,547.345769 |
| Net recorded profit | 3,966,902.974050 |

Negative recorded profit offsets 49.4691% of accumulated
positive recorded profit.

The average negative recorded profit per negative-profit
item is -114.952266.

The average positive recorded profit per positive-profit
item is 53.933486.

These measures describe recorded financial amounts.
They do not establish recognized accounting profit,
recoverable losses, or causal relationships.

### 18.8 Lower-Tail Profit Concentration

The first profit percentile is approximately -415.599402.

| Measure | Observed result |
|---|---:|
| Items below the first percentile | 1,806 |
| Share of all item records | 1.000449% |
| Share of negative-profit items | 5.345726% |
| Approximate lower-tail recorded profit | -1.110378 million |
| Share of absolute negative recorded profit | 28.591839% |

Approximately 1% of all item records account for
28.59% of accumulated absolute negative recorded profit.

This concentration supports further investigation
across product, category, market, discount, and temporal
dimensions.

Extreme observations remain in all full-population
financial calculations.

### 18.9 Histogram Coverage

Seven full-range histograms include all 180,519
commercial item records.

The additional detailed profit histogram uses a
first-to-ninety-ninth percentile viewing range.

| Detailed profit-view measure | Result |
|---|---:|
| Included records | 176,914 |
| Below viewing range | 1,806 |
| Above viewing range | 1,799 |
| Total population | 180,519 |
| Included percentage | 98.0030% |

The detailed view changes visualization coverage only.

Histogram percentages use the full commercial item
population as their denominator.

### 18.10 Figure Inventory

All figures are stored under reports/eda/figures/.

| Figure | Filename |
|---|---|
| 01 | 01_shipping_duration_distribution.png |
| 02 | 02_shipping_duration_boxplots.png |
| 03 | 03_shipping_duration_difference.png |
| 04 | 04_item_quantity_distribution.png |
| 05 | 05_recorded_amount_distributions.png |
| 06 | 06_recorded_profit_distribution.png |
| 07 | 07_reported_rate_distributions.png |

The figures are generated using Matplotlib and exported
as PNG images at 150 DPI.

Discrete measures use integer-category frequencies.
Financial histograms use equal-width numerical bins.

Shipping-duration box plots use the conventional
1.5 x IQR whisker rule.

All seven figures passed file-readability validation.
Their supplied visual representations were reviewed
for titles, labels, legends, and presentation quality.

### 18.11 Final Validation Evidence

| Validation | Result |
|---|---|
| Descriptive variable coverage | 11 of 11 passed |
| Missing and non-finite value checks | Passed |
| Logistics mean reconciliation | Passed |
| Frequency-weighted duration totals | Passed |
| Fulfillment outcome partition | Passed |
| Commercial quantity reconciliation | Passed |
| Histogram population coverage | 8 of 8 passed |
| Recorded profit decomposition | Passed |
| Lower-tail contribution validation | Passed |
| Original analytical population preservation | Passed |
| Generated figures | 7 of 7 passed |
| Notebook cells | 20 |
| Markdown cells | 10 |
| Code cells | 10 |
| Sequential execution counts | 1 through 10 |
| Notebook error outputs | 0 |

### 18.12 Business Investigation Priorities

The observed distribution patterns establish the
following priorities:

1. Identify shipping modes and regions with concentrated
   fulfillment delays.

2. Evaluate both delay frequency and accumulated
   positive delay days.

3. Investigate product and category concentrations of
   recorded negative profit.

4. Examine lower-tail profit contributions without
   automatically excluding extreme observations.

5. Investigate temporal changes in item quantity and
   order composition.

These priorities are descriptive investigation
recommendations rather than confirmed root causes
or quantified business savings.

The additional contribution measures are exploratory
analytical measures and do not replace the approved
Phase 5 business KPI contracts.

### 18.13 Next Implementation Milestone

The next milestone is Phase 6.5:
Logistics Performance Analysis.

Subsequent analysis will examine shipping modes,
markets, regions, delay severity, cancellation behavior,
and potential operational improvement priorities.

All downstream analysis remains conditional on
successful SQL-Python KPI reconciliation.


## 19. Logistics Performance Analysis

### 19.1 Implementation Overview

| Property | Value |
|---|---|
| Milestone | Phase 6.5 |
| Validation date | 2026-12-03 |
| Total logistics orders | 65,752 |
| Eligible logistics orders | 62,897 |
| Shipping modes | 4 |
| Markets | 5 |
| Regional groups | 23 |
| Region-mode combinations | 92 |
| Additional analytical figures | 6 |
| Total EDA figures | 13 |

This milestone extends the reconciled descriptive
analytical workflow through dimensional logistics
performance analysis.

The implementation preserves the established order-level
analytical grain and approved Phase 5 KPI contracts.

No SQL marts, source records, ETL logic, or analytical
population definitions were modified.

### 19.2 Analytical Methodology

Fulfillment performance is evaluated using complementary
analytical perspectives:

- Late fulfillment rate.
- Absolute late-order volume.
- Contribution to the overall late-order population.
- Accumulated positive delay days.
- Average delay among late orders.
- Severe delay frequency and contribution.
- Cancellation rate and cancellation volume.

Late fulfillment rates use eligible orders.

Cancellation rates use all recorded orders.

Average late delay uses late orders only.

Accumulated positive delay days exclude negative
duration differences associated with early orders.

Three-day and four-day late orders are classified
as severe delays for exploratory analysis.

This classification is not an independently
established business SLA.

### 19.3 Shipping Mode Performance

| Shipping mode | Eligible orders | Late orders | Late rate (%) | Late-order contribution (%) |
|---|---:|---:|---:|---:|
| First Class | 9,602 | 9,602 | 100.0000 | 26.6367 |
| Second Class | 12,256 | 9,803 | 79.9853 | 27.1943 |
| Same Day | 3,407 | 1,648 | 48.3710 | 4.5717 |
| Standard Class | 37,632 | 14,995 | 39.8464 | 41.5973 |
| Total | 62,897 | 36,048 | 57.3127 | 100.0000 |

First Class has the highest observed late fulfillment
rate.

Standard Class contributes the largest absolute
late-order volume despite having the lowest mode-level
late fulfillment rate.

The eligible-order-weighted overall late rate is
57.3127%.

The unweighted arithmetic mean of the four mode rates
is 67.0507%.

The unweighted mean does not represent the overall
business late fulfillment rate.

### 19.4 Shipping Mode Delay Severity

| Shipping mode | Positive delay days | Average late delay | Delay contribution (%) | Severe late orders |
|---|---:|---:|---:|---:|
| Second Class | 24,548 | 2.5041 | 42.0847 | 4,908 |
| Standard Class | 22,532 | 1.5026 | 38.6285 | 0 |
| First Class | 9,602 | 1.0000 | 16.4615 | 0 |
| Same Day | 1,648 | 1.0000 | 2.8253 | 0 |
| Total | 58,330 | 1.6181 | 100.0000 | 4,908 |

Second Class contributes the largest accumulated
positive delay-day total and has the highest average
delay among late orders.

Second Class and Standard Class together contribute
approximately 80.71% of positive delay days.

All 4,908 observed severe late orders belong to
Second Class.

Approximately 50.07% of Second Class late orders
are three or four calendar days late.

Standard Class demonstrates the limitations of using
signed duration differences alone.

Its accumulated positive delay days total 22,532,
while absolute early-duration differences total 22,737.

The resulting net signed difference is -205 days,
despite 14,995 late orders.

Positive delay measures are therefore retained
alongside signed averages.

### 19.5 Market Fulfillment Performance

| Market | Eligible orders | Late orders | Late rate (%) | Positive delay days |
|---|---:|---:|---:|---:|
| Europe | 17,763 | 10,199 | 57.4171 | 16,533 |
| Pacific Asia | 16,853 | 9,720 | 57.6752 | 15,771 |
| LATAM | 16,414 | 9,339 | 56.8966 | 15,084 |
| USCA | 8,178 | 4,704 | 57.5202 | 7,598 |
| Africa | 3,689 | 2,086 | 56.5465 | 3,344 |

The difference between the highest and lowest observed
market late fulfillment rates is approximately
1.13 percentage points.

Europe has the highest late-order volume,
accumulated positive delay days, and severe-delay
count among the five markets.

Europe, Pacific Asia, and LATAM together account for
47,388 positive delay days, approximately 81.24%
of the overall positive delay total.

These market-level differences do not establish
geographical causation.

### 19.6 Regional Fulfillment Performance

Regional analysis preserves the composite grouping of
market and order region.

| Investigation perspective | Leading region | Observed result |
|---|---|---:|
| Highest late rate | Central Africa | 60.0375% |
| Lowest late rate | Canada | 52.5773% |
| Highest late-order volume | Western Europe | 5,585 |
| Highest positive delay days | Western Europe | 9,093 |
| Highest average late delay | Central Asia | 1.7353 days |
| Highest severe-delay count | Western Europe | 783 |

Western Europe and Central America together account for:

- 10,741 late orders.
- 17,405 positive delay days.
- 1,466 severe late orders.

Their combined contribution represents approximately
29.84% of accumulated positive delay days.

Population sizes are considered alongside relative
rates when identifying investigation priorities.

### 19.7 Region-Shipping Mode Performance Matrix

The multidimensional analysis includes all 92 observed
combinations of 23 regions and four shipping modes.

The complete grouping preserves:

- Market.
- Order region.
- Shipping mode key.
- Shipping mode label.

All 23 regions contain eligible First Class orders
and exhibit a First Class late fulfillment rate of 100%.

All severe late orders remain concentrated in
Second Class across the observed regions.

Western Europe and Central America account for
1,466 severe late orders, representing approximately
29.87% of the overall severe-delay population.

| Region | Shipping mode | Positive delay days |
|---|---|---:|
| Western Europe | Second Class | 3,849 |
| Western Europe | Standard Class | 3,479 |
| Central America | Second Class | 3,453 |
| Central America | Standard Class | 3,243 |
| Combined | | 14,024 |

These four combinations contribute approximately
24.04% of overall positive delay days.

The heatmap uses a fixed 0-100% late-rate scale and
includes eligible-order denominators.

A separate aligned panel presents absolute severe
late-order counts.

Undefined rates are not treated as zero rates.

Small subgroup populations require careful
interpretation.

### 19.8 Cancellation and Eligibility Analysis

| Fulfillment classification | Orders |
|---|---:|
| Eligible | 62,897 |
| Consistent cancelled | 2,855 |
| Unknown outcome | 0 |
| Conflicting outcome | 0 |
| Total | 65,752 |

Overall cancellation rate: 4.3421%.

Overall eligibility rate: 95.6579%.

The source cancellation flag and the consistent
cancelled classification agree in the observed snapshot.

These measures remain conceptually distinct under
the established KPI contract.

| Shipping mode | Cancelled orders | Cancellation rate (%) | Cancellation contribution (%) |
|---|---:|---:|---:|
| Standard Class | 1,692 | 4.3027 | 59.2644 |
| Second Class | 522 | 4.0851 | 18.2837 |
| First Class | 477 | 4.7326 | 16.7075 |
| Same Day | 164 | 4.5926 | 5.7443 |

First Class has the highest mode-level cancellation rate.

Standard Class contributes approximately 59.26%
of all cancelled orders.

USCA has the highest market-level cancellation rate
at 4.6742%.

Europe has the highest market-level cancellation
volume with 798 orders.

Canada has the highest observed regional cancellation
rate at 5.8252%, based on 18 cancellations among
309 recorded orders.

Western Europe has the highest regional cancellation
volume with 447 orders.

### 19.9 Commercial Cancellation Association

Commercial item records associated with cancelled
orders are identified through parent-order membership.

| Measure | Count | Share of corresponding population (%) |
|---|---:|---:|
| Cancelled parent orders | 2,855 | 4.3421 |
| Associated commercial items | 7,754 | 4.2954 |
| Associated recorded units | 16,488 | 4.2929 |

The parent-order membership filter preserves the
commercial order-item analytical grain.

These commercial observations remain part of the
original analytical population.

They do not establish lost revenue, confirmed refunds,
recognized financial losses, or recoverable sales.

### 19.10 Operational Investigation Priorities

The observed evidence supports the following
investigation priorities:

1. Investigate First Class schedule definitions,
   observed shipping durations, and the geographically
   widespread late fulfillment pattern.

2. Investigate Second Class delay severity,
   particularly three-day and four-day delays.

3. Evaluate Standard Class operational volume and
   cancellation concentration.

4. Prioritize Western Europe and Central America
   for detailed high-volume delay investigations.

5. Investigate the four leading region-mode
   combinations contributing to accumulated delays.

6. Review source data generation and business
   definitions before attributing the observed
   patterns to operational processes.

These recommendations are descriptive investigation
priorities rather than confirmed root causes,
forecasted improvements, or quantified cost savings.

### 19.11 Figure Inventory

| Figure | Filename |
|---|---|
| 08 | 08_shipping_mode_performance.png |
| 09 | 09_shipping_mode_delay_severity.png |
| 10 | 10_market_fulfillment_performance.png |
| 11 | 11_regional_fulfillment_performance.png |
| 12 | 12_region_mode_performance_heatmap.png |
| 13 | 13_cancellation_performance.png |

All figures are stored under reports/eda/figures/.

The six additional figures use aggregate analytical
information without displaying individual order
or item identifiers.

All 13 EDA figure files passed image-readability
validation.

Previously committed figures showed no tracked
content modifications following notebook regeneration.

### 19.12 Analytical Validation Evidence

| Validation | Actual result |
|---|---|
| Shipping mode KPI comparisons | 76 of 76 passed |
| Market KPI comparisons | 95 of 95 passed |
| Regional KPI comparisons | 437 of 437 passed |
| Region-mode KPI comparisons | 1,748 of 1,748 passed |
| Cancellation group instances | 124 |
| Cancellation reference comparisons | 868 of 868 passed |
| Delay severity reconciliation | Passed |
| Regional-to-market rollup | Passed |
| Region-mode-to-region rollup | Passed |
| Region-mode-to-shipping-mode rollup | Passed |
| Weighted rate reconstruction | Passed |
| Weighted average reconstruction | Passed |
| Eligibility population partition | Passed |
| Commercial cancelled-order coverage | Passed |
| Saved logistics checkpoints | 5 of 5 passed |
| Notebook cells | 30 |
| Markdown cells | 15 |
| Code cells | 15 |
| Sequential execution counts | 1 through 15 |
| Notebook error outputs | 0 |
| Figure inventory and readability | 13 of 13 passed |

The cancellation comparisons use previously
SQL-reconciled dimensional reference tables.

These downstream checks overlap with the established
Phase 6.3 reconciliation coverage and should not be
counted as additional unique business KPI contracts.

### 19.13 Regenerated Reconciliation Report Audit

The clean notebook execution regenerated
reports/eda/kpi_reconciliation.csv.

The regenerated report was compared against the
previously committed version.

| Audit measure | Actual result |
|---|---:|
| Previous report rows | 4,853 |
| Current report rows | 4,853 |
| Report columns | 10 |
| Changed rows | 444 |
| Changed SQL values | 444 |
| Changed absolute-difference fields | 441 |
| Changed Python values | 0 |
| Changed tolerance fields | 0 |
| Changed validation statuses | 0 |
| Accepted financial field changes | 885 |
| Unexpected changed fields | 0 |
| Maximum observed numerical change | 0.00000230 |
| Allowed absolute financial tolerance | 0.0001 |

Report schema, comparison key coverage, scope
inventories, and validation statuses remained unchanged.

All observed numerical changes were restricted to
commercial financial measures and their corresponding
absolute-difference fields.

The maximum observed numerical change represented
2.3% of the established absolute financial tolerance.

The observed pattern is consistent with floating-point
aggregation-order variation.

The exact PostgreSQL execution mechanism was not
independently established.

The regenerated report is retained to maintain
consistency with the latest notebook execution.

### 19.14 Limitations

Shipping durations describe recorded calendar-day
differences rather than confirmed final customer
receipt times.

Accumulated positive delay days do not represent
operational downtime or quantified financial cost.

The severe-delay threshold is exploratory and does
not establish an official business SLA.

Commercial cancellation associations do not establish
recognized revenue adjustments or financial losses.

The analysis remains descriptive and does not
establish causation or future performance.

### 19.15 Next Implementation Milestone

The next milestone is Phase 6.6:
Commercial Intelligence Analysis.

Subsequent analysis will examine recorded sales,
discounts, net amounts, profitability, product and
category concentration, and commercial loss patterns.

All subsequent analytical work remains conditional
on successful SQL-Python KPI reconciliation.


## Phase 6.6 — Commercial Performance Analysis

### Objective

Evaluate recorded commercial performance across the validated item-grain analytical mart using descriptive financial, portfolio, concentration, discount, geographical, and customer segment analysis.

The analysis preserves the established commercial KPI contracts and includes all recorded commercial items, including those associated with cancelled orders.

### Analytical Population

| Measure | Validated value |
|---|---:|
| Recorded item records | 180,519 |
| Distinct parent orders | 65,752 |
| Recorded units | 384,079 |
| Product groups | 118 |
| Category groups | 51 |
| Department groups | 11 |
| Markets | 5 |
| Regions | 23 |
| Customer segments | 3 |
| Discount bands | 6 |

### Implemented Analysis

| Step | Analytical component | Result |
|---|---|---|
| 6.6A | Overall commercial performance | PASS |
| 6.6B | Product, category, and department analysis | PASS |
| 6.6C | Sales concentration and Pareto analysis | PASS |
| 6.6D | Negative-profit concentration | PASS |
| 6.6E | Discount bands and observed profitability | PASS |
| 6.6F | Market, region, and customer segment performance | PASS |

### Overall Commercial Performance

| Measure | Observed value |
|---|---:|
| Recorded line sales | 36,784,735.0134 |
| Recorded discount amount | 3,730,378.4026 |
| Recorded net amount | 33,054,402.3802 |
| Recorded item profit | 3,966,902.9741 |
| Recorded discount-to-sales ratio | 10.1411% |
| Recorded profit-to-net ratio | 12.0011% |
| Average recorded sales per order | 559.4466 |
| Average recorded profit per order | 60.3313 |

Financial amounts are expressed in source amount units. No currency or accounting recognition policy is assumed.

The recorded net amount exceeds the implied net amount calculated from recorded sales less recorded discounts by approximately 45.769429 source amount units.

This residual is documented rather than corrected because the commercial KPI contracts preserve recorded source measures.

### Portfolio Performance and Concentration

Product, category, and department summaries preserve their dimensional identifiers and reconcile to the overall commercial totals.

The category dimension contains 51 observed identifiers and 50 distinct names. The two Electronics categories are retained separately using their category identifiers.

| Portfolio dimension | Groups required to reach at least 80% of sales | Total groups | Achieved sales contribution |
|---|---:|---:|---:|
| Product | 8 | 118 | 84.7233% |
| Category | 8 | 51 | 84.8647% |
| Department | 3 | 11 | 80.7377% |

Product ID 1004 contributes 18.8384% of recorded sales. The Fishing category is the highest-selling category under the recorded source classification.

The Fan Shop department contributes 46.5244% of recorded sales and 46.2365% of recorded profit.

These results demonstrate observed portfolio concentration rather than future demand or confirmed supply dependency.

### Negative-Profit Analysis

| Measure | Observed value |
|---|---:|
| Negative-profit items | 33,784 |
| Negative-profit item rate | 18.7149% |
| Zero-profit items | 1,177 |
| Positive-profit items | 145,558 |
| Positive recorded profit | 7,850,450.319819 |
| Absolute negative profit | 3,883,547.345769 |
| Net recorded profit | 3,966,902.974050 |
| Positive profit offset | 49.4691% |

The ten products ranked highest by absolute negative profit contribute 90.1691% of accumulated negative-profit magnitude.

Three products exhibit negative aggregate recorded profit. Their combined population is 36 item records, and their combined recorded profit is approximately -1,390.63 source amount units.

Negative-profit concentration is distinguished from negative aggregate profitability. High-volume products may contribute substantial negative-profit amounts while retaining positive aggregate recorded profit.

Small product populations require contextual investigation before commercial decisions are made.

### Discount Band Analysis

Source-reported discount rates were normalized to integer basis points solely for consistent band classification.

All 18 distinct observed discount rates were preserved. The maximum normalization difference was 0.000000007, below the permitted classification tolerance of 0.0000001.

| Discount band | Items | Negative-profit rate | Profit-to-net ratio |
|---|---:|---:|---:|
| 0% | 10,028 | 18.3785% | 13.0932% |
| Above 0–5% | 50,143 | 18.6826% | 11.8242% |
| Above 5–10% | 40,116 | 18.3667% | 12.3041% |
| Above 10–15% | 30,087 | 18.9451% | 11.7674% |
| Above 15–20% | 40,116 | 19.0747% | 11.6585% |
| Above 20–25% | 10,029 | 18.4764% | 12.5157% |

All six discount bands reconcile to the overall commercial and negative-profit populations.

Observed negative-profit frequency and aggregate profit-to-net ratios do not exhibit a consistently monotonic relationship with discount level.

Average recorded profit per item decreases across the observed discount bands, from 26.6666 in the zero-discount band to 19.1342 in the highest band.

The above 0–5% discount band contributes the largest absolute negative-profit amount, approximately 1.173 million source amount units, representing 30.2166% of the overall absolute negative-profit amount.

These descriptive comparisons do not establish discount causality or identify an optimal discount policy.

### Market Commercial Performance

| Market | Recorded sales share | Profit-to-net ratio | Negative-profit rate |
|---|---:|---:|---:|
| Europe | 29.5568% | 11.9707% | 18.7455% |
| LATAM | 27.9399% | 12.1627% | 18.5836% |
| Pacific Asia | 22.4923% | 11.5378% | 18.9190% |
| USCA | 13.7735% | 12.3930% | 18.6519% |
| Africa | 6.2375% | 12.2265% | 18.5810% |

Europe contributes the largest recorded sales and aggregate recorded profit.

Europe and LATAM jointly contribute approximately 57.50% of recorded sales.

USCA exhibits the highest market-level recorded profit-to-net ratio, while Pacific Asia exhibits the lowest ratio and highest negative-profit item rate.

LATAM reports the highest average recorded sales per parent order at 598.1964 source amount units.

### Regional Commercial Performance

Western Europe reports the highest regional recorded sales, aggregate recorded profit, and absolute negative-profit amount.

| Measure | Western Europe |
|---|---:|
| Parent orders | 10,010 |
| Recorded items | 27,109 |
| Recorded sales | 5,894,380.7651 |
| Recorded profit | 625,446.0805 |
| Absolute negative profit | 629,910.2689 |
| Sales contribution | 16.0240% |

Western Europe is also a logistics investigation priority based on the preceding fulfillment analysis.

Southern Africa exhibits the highest regional profit-to-net ratio at 15.0884%, based on 1,157 item records and 398 parent orders.

Central Africa reports the highest regional negative-profit item rate at 19.9165%.

East Africa reports the highest regional average recorded sales per parent order at 613.7600 source amount units.

Population sizes must accompany regional rankings. Commercial and logistics observations do not establish a causal relationship between shipping performance and profitability.

### Customer Segment Performance

| Segment | Parent orders | Recorded items | Sales share | Profit share | Profit-to-net ratio |
|---|---:|---:|---:|---:|---:|
| Consumer | 34,119 | 93,504 | 51.9123% | 52.2697% | 12.0802% |
| Corporate | 19,856 | 54,789 | 30.3615% | 30.3152% | 11.9890% |
| Home Office | 11,777 | 32,226 | 17.7262% | 17.4151% | 11.7901% |

The Consumer segment contributes the largest recorded commercial volume and aggregate recorded profit.

The Corporate segment reports the highest average recorded sales per order at 562.4701 source amount units.

The Home Office segment exhibits the highest observed negative-profit item rate at 18.8481%.

Profit-to-net ratios and negative-profit frequencies show relatively narrow differences across the three observed customer segments.

The analysis remains at the customer segment level and does not expose individual customer identities.

### Validation Evidence

The following analytical validations completed successfully:

- Commercial item grain and parent-order coverage.
- Overall commercial SQL-Python KPI reconciliation.
- Product, category, and department reconciliation.
- Product-to-category and product-to-department additive rollups.
- Category identifier preservation.
- Pareto ranking and minimum threshold boundary validation.
- Profit population partitions and financial decomposition.
- Discount normalization and boundary classification.
- Discount band population and additive KPI reconciliation.
- Existing SQL reconciliation evidence for market, region, and customer segment groups.
- Cross-mart dimensional parent-order count validation.
- Regional-to-market commercial rollup.
- Financial ratio and weighted contribution validation.
- Original analytical population and KPI preservation.
- Figure generation and readability checks.

The portfolio analysis verified 1,080 SQL-Python KPI comparisons across product, category, and department dimensions.

The market, region, and customer segment analysis verified 186 previously reconciled SQL-Python comparison records.

These comparison counts represent validation evidence for the selected dimensions and are not additional unique comparisons beyond the integrated Phase 6.3 reconciliation inventory.

### Generated Figures

| Figure | Filename |
|---|---|
| 14 | `14_overall_commercial_performance.png` |
| 15 | `15_product_commercial_performance.png` |
| 16 | `16_category_commercial_performance.png` |
| 17 | `17_department_commercial_performance.png` |
| 18 | `18_sales_concentration_pareto.png` |
| 19 | `19_negative_profit_concentration.png` |
| 20 | `20_discount_band_profitability.png` |
| 21 | `21_market_commercial_performance.png` |
| 22 | `22_regional_commercial_performance.png` |
| 23 | `23_customer_segment_commercial_performance.png` |

All figures are located in `reports/eda/figures/`.

The commercial analysis adds ten figures, bringing the cumulative EDA figure inventory to 23.

### Business Investigation Priorities

1. Monitor commercial concentration across the leading products, categories, and departments.
2. Review accumulated negative-profit amounts alongside commercial volume and relative profitability.
3. Investigate the small set of products exhibiting negative aggregate recorded profit.
4. Evaluate discount bands alongside product mix and recorded commercial amounts.
5. Prioritize Europe and Western Europe for coordinated commercial and fulfillment investigation.
6. Investigate the comparatively lower recorded profit-to-net ratio observed in Pacific Asia.
7. Monitor the Consumer segment because of its substantial contribution to commercial volume.

### Scope and Limitations

All findings describe the observed historical dataset.

The analysis does not perform hypothesis testing, statistical inference, predictive modelling, machine learning, or forecasting.

Recorded sales and profit are not assumed to represent recognized accounting revenue or standardized accounting profit.

Negative recorded profit does not independently establish financial loss under a specific accounting policy.

Cancelled-order commercial records remain within the approved commercial analytical population.

No causal claims are made about discounts, geography, customer segments, shipping performance, or profitability.

The analysis does not modify warehouse data, ETL processes, source records, or SQL mart definitions.

### Analytical Checkpoint

All six commercial numerical analysis sections have reported successful validation.

The saved notebook contains 42 cells, including 21 Markdown cells and 21 sequentially executed code cells, with zero stored error outputs.

Final repository validation and version-control publication are performed as the Phase 6.6G checkpoint.

## Phase 6.7 — Temporal Performance and Order Composition Analysis

### Objective

Analyze historical commercial and logistics performance over time, examine changes in order composition and product mix, and establish valid comparisons across equivalent reporting periods.

### Implementation

The temporal analysis was implemented in `notebooks/eda.ipynb` using the validated logistics and commercial analytical marts.

The implementation includes:

- **6.7A — Temporal Coverage Validation:** Validated order-date and shipping-date coverage, monthly populations, cross-mart alignment, and existing SQL reconciliation evidence.
- **6.7B — Monthly Commercial Performance:** Analyzed monthly recorded sales, net amounts, profitability, and month-over-month and year-over-year changes.
- **6.7C — Monthly Logistics Performance:** Analyzed monthly order volumes, late fulfillment rates, cancellation rates, shipping durations, and delay severity.
- **6.7D — Order Composition:** Aggregated commercial item records to order grain and analyzed basket size, recorded quantities, and single-item and single-unit order proportions.
- **6.7E — Structural Transition and Product Mix:** Examined the observed late-2017 commercial transition using descriptive sales decomposition and product mix comparisons.
- **6.7F — Annual and Comparable-Period Analysis:** Compared observed annual performance and equivalent January reporting periods.

### Reporting Coverage

| Date role | Observed monthly coverage | Months |
|---|---|---:|
| Order date | January 2015–January 2018 | 37 |
| Shipping date | January 2015–February 2018 | 38 |

Full-calendar-year comparisons are restricted to 2015–2017. January-to-January comparisons include 2015–2018.

Observed calendar coverage does not establish complete source capture.

### Analytical Controls

- Preserved order-level and order-item-level analytical grain.
- Reconciled monthly commercial and logistics measures against existing SQL reference evidence.
- Used appropriate denominator-weighted rates and averages.
- Preserved recorded source amounts without reconstructing financial values from reported rates.
- Validated order composition and additive commercial totals.
- Used descriptive comparisons without statistical inference or causal claims.
- Corrected intermediate figure inventory checks to permit artifacts generated by subsequent analytical stages while retaining required-prefix, uniqueness, and nonempty-file validation.

### Generated Figures

| Figure | File |
|---|---|
| 24 | `24_monthly_commercial_performance.png` |
| 25 | `25_monthly_commercial_growth.png` |
| 26 | `26_monthly_logistics_performance.png` |
| 27 | `27_monthly_order_composition.png` |
| 28 | `28_recorded_sales_change_decomposition.png` |
| 29 | `29_product_mix_transition.png` |

All figures are stored in `reports/eda/figures/`.

### Validation Evidence

| Validation | Observed result |
|---|---|
| Notebook cells | 59 |
| Code cells | 32 |
| Saved execution counts | Consecutive 36–67 |
| Notebook error outputs | 0 |
| Temporal analysis completion checkpoints | 6/6 PASS |
| Figure inventory and readability | 29/29 PASS |
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Duplicate reconciliation keys | 0 |
| Numeric tolerance violations | 0 |
| Sensitive field references in screened notebook outputs | 0 |
| Tracked sensitive paths covered by the screening command | 0 |
| Git whitespace errors reported | 0 |

The consecutive execution counts demonstrate sequential execution. Independent fresh-kernel reproducibility verification remains part of the final EDA validation.

### Reconciliation Report Change Audit

The regenerated `reports/eda/kpi_reconciliation.csv` was compared with the previously committed report.

| Audit measure | Observed result |
|---|---:|
| Changed records | 463 |
| Changed fields | 922 |
| Changed SQL values | 463 |
| Changed absolute differences | 459 |
| Changed Python values | 0 |
| Changed tolerance values | 0 |
| Changed validation statuses | 0 |
| Changed logistics records | 0 |
| Numeric comparisons | 4,814 |
| Maximum financial absolute difference | 0.00002358 |
| Allowed financial absolute tolerance | 0.00010000 |
| Tolerance violations | 0 |

All changed records belong to the commercial domain. The observed differences are consistent with floating-point aggregation precision variation. No KPI definitions or validation tolerances were changed.

### Limitations

- Recorded commercial amounts include cancelled-order items and are expressed in source units.
- Recorded commercial amounts must not be interpreted as recognized accounting revenue or audited profit.
- Observed changes in basket size and product mix do not establish their underlying causes.
- Calendar coverage does not guarantee complete source capture.
- Partial-year observations must not be compared directly with complete annual periods.
- Automated output and file-path screening does not constitute a comprehensive secret scan.
- Fresh-kernel reproducibility and final publication privacy checks remain part of the final EDA validation.

## Phase 6.8 — Outlier Analysis and Descriptive Correlations

### Objective

Identify unusual commercial and logistics observations, quantify their observed business contributions, examine numerical associations, and document analytical limitations without removing or modifying source records.

### Implementation

The analysis was implemented in `notebooks/eda.ipynb` using the previously validated analytical populations and KPI definitions.

The implementation comprises:

- **6.8A — Numerical Feature Selection and Baseline Validation:** Validated numerical feature availability, data types, missing-value semantics, finite values, analytical grain, and original KPI preservation.
- **6.8B — Commercial IQR Outlier Analysis:** Calculated feature-specific IQR fences, lower-tail and upper-tail flags, unique flagged populations, and overlapping outlier classifications.
- **6.8C — Outlier Concentration and Business Impact:** Quantified commercial contributions, profit-tail performance, and dimensional loss concentration.
- **6.8D — Logistics Unusual-Value and Delay Severity Analysis:** Distinguished statistical unusual values from business-defined fulfillment outcomes and examined delay severity.
- **6.8E — Pearson and Spearman Descriptive Correlations:** Calculated and independently reconciled correlation matrices for the commercial and logistics populations.
- **6.8F — Correlation Interpretation and Analytical Limitations:** Documented selected numerical relationships, mathematical dependencies, business investigation priorities, and interpretation limitations.

### Analytical Populations

| Domain | Analytical grain | Observations | Numerical features |
|---|---|---:|---:|
| Commercial | Order item | 180,519 | 8 |
| Logistics | Eligible order | 62,897 | 3 |

The logistics source population contains 65,752 orders. The 2,855 non-eligible orders remain excluded from duration-based analysis according to the validated KPI contract.

No source observations were removed or modified.

### Commercial Outlier Methodology

The IQR screening method uses the following definitions:

- IQR = Q3 − Q1.
- Lower fence = Q1 − 1.5 × IQR.
- Upper fence = Q3 + 1.5 × IQR.
- Values strictly below or above their respective fences are flagged.
- Values equal to the fences are not classified as outliers.

Full numerical precision was used for classification. Independent Boolean flags preserve the original analytical records.

### Commercial Outlier Results

| Numerical feature | Lower-tail flags | Upper-tail flags | Total flags | Flag rate |
|---|---:|---:|---:|---:|
| Recorded item profit | 13,727 | 5,215 | 18,942 | 10.4931% |
| Reported profit ratio | 17,300 | 0 | 17,300 | 9.5835% |
| Recorded discount amount | 0 | 7,537 | 7,537 | 4.1752% |
| Recorded unit price | 0 | 2,048 | 2,048 | 1.1345% |
| Recorded net amount | 0 | 1,943 | 1,943 | 1.0763% |
| Recorded line sales | 0 | 488 | 488 | 0.2703% |
| Quantity | 0 | 0 | 0 | 0.0000% |
| Reported discount rate | 0 | 0 | 0 | 0.0000% |

| Population measure | Observed result |
|---|---:|
| Total feature-level flags | 48,258 |
| Unique flagged item records | 30,034 |
| Records without flags | 150,485 |
| Records with multiple flags | 15,654 |
| Overall flagged record rate | 16.6376% |
| Historical six-feature flagged records | 25,789 |
| Additional rate-only flagged records | 4,245 |

The six-feature outlier population reproduced the historical data profiling result.

### Commercial Business Impact

The flagged population represents 16.6376% of commercial item records, 25.2135% of recorded sales, and 90.7798% of absolute negative profit.

| Measure | IQR flagged | Not IQR flagged |
|---|---:|---:|
| Negative-profit rate | 62.1396% | 10.0482% |
| Average recorded profit per item | -66.2762 | 39.5883 |
| Recorded profit-to-net ratio | -24.3690% | 23.9388% |

The lower profit tail contains 13,727 item records, representing 7.6042% of all commercial item records and 40.6317% of negative-profit item records.

| Loss concentration measure | Observed result |
|---|---:|
| Overall absolute negative profit | 3,883,547.3458 |
| Lower-tail absolute negative profit | 3,284,098.0359 |
| Lower-tail share of absolute negative profit | 84.5644% |

All financial amounts are expressed in source amount units.

### Dimensional Loss Concentration

A total of 180 dimensional groups were validated across 118 products, 51 categories, and 11 departments.

| Dimension | Selected groups ranked by lower-tail loss | Recorded sales share | Lower-tail loss share |
|---|---:|---:|---:|
| Product | 10 | 89.9757% | 90.7491% |
| Category | 10 | 90.2271% | 90.9891% |
| Department | 5 | 94.4556% | 95.2116% |

The Fan Shop department represents 48.6155% of lower-tail losses and 46.5244% of recorded sales.

Dimensional loss concentration must be interpreted alongside transaction volume, product characteristics, and overall profitability.

### Logistics Unusual Values and Delay Severity

No IQR flags were identified for actual or scheduled shipping durations individually.

The shipping-days difference feature produced lower and upper fences of -1.5 and 2.5 calendar days, respectively.

| Measure | Observed result |
|---|---:|
| Eligible orders | 62,897 |
| Unique IQR-flagged orders | 12,518 |
| Overall logistics IQR flag rate | 19.9024% |
| Early-tail outliers | 7,610 |
| Late-tail outliers | 4,908 |
| Late orders within IQR fences | 31,140 |
| Total positive delay days | 58,330 |
| Severe positive delay days | 17,180 |
| Severe share of late orders | 13.6152% |
| Severe share of positive delay days | 29.4531% |

All 4,908 severe late orders belong to Second Class.

First Class has a 100% late fulfillment rate despite having no IQR outliers. Standard Class early-tail outliers represent early fulfillment rather than late fulfillment failures.

These observations demonstrate that descriptive outlier screening cannot replace business-defined operational KPI monitoring.

### Descriptive Correlation Analysis

Pearson and Spearman correlations were calculated separately for commercial and logistics numerical features.

Pearson coefficients were independently reconciled using NumPy. Spearman coefficients were reconciled using Pearson correlation on average-ranked values.

| Validation measure | Observed result |
|---|---:|
| Correlation matrices | 4 |
| Commercial unique feature pairs | 28 |
| Logistics unique feature pairs | 3 |
| Total unique feature pairs | 31 |
| Unique pair coefficients reconciled | 62 |
| Matrix cells independently reconciled | 146 |
| Maximum coefficient difference | 2.176 × 10^-14 |
| Absolute numerical tolerance | 1 × 10^-10 |

### Selected Commercial Correlation Findings

| Relationship | Pearson | Spearman |
|---|---:|---:|
| Recorded line sales and recorded net amount | 0.9897 | 0.9863 |
| Recorded item profit and reported profit ratio | 0.8237 | 0.8080 |
| Recorded discount amount and reported discount rate | 0.6600 | 0.7953 |
| Quantity and recorded unit price | -0.4762 | -0.6151 |
| Recorded net amount and recorded item profit | 0.1335 | 0.4413 |
| Recorded line sales and recorded item profit | 0.1318 | 0.4363 |
| Recorded item profit and reported discount rate | -0.0186 | -0.0537 |

The largest commercial correlation method difference was observed between recorded net amount and recorded item profit, with an absolute difference of 0.3078.

The cause of the difference between Pearson and Spearman coefficients is not established.

### Logistics Correlation Findings

| Relationship | Pearson | Spearman |
|---|---:|---:|
| Actual and scheduled shipping days | 0.5138 | 0.4967 |
| Actual shipping days and duration difference | 0.6145 | 0.6060 |
| Scheduled shipping days and duration difference | -0.3611 | -0.3540 |

Relationships involving the duration difference require caution because the difference is calculated directly from actual and scheduled shipping durations.

### Correlation Interpretation

Thirteen selected feature-pair relationships were documented and reconciled against the validated correlation matrices.

| Classification | Relationships |
|---|---:|
| Related commercial measures | 5 |
| Observed associations | 5 |
| Mathematical dependencies | 3 |
| Total | 13 |

The interpretation includes business relevance, limitations, and appropriate follow-up investigations. Ten analytical limitations were documented.

### Generated Figures

| Figure | Filename |
|---|---|
| 30 | `30_commercial_iqr_outliers.png` |
| 31 | `31_commercial_outlier_business_impact.png` |
| 32 | `32_logistics_iqr_and_delay_severity.png` |
| 33 | `33_commercial_pearson_spearman_correlations.png` |
| 34 | `34_logistics_pearson_spearman_correlations.png` |

All figures are stored in `reports/eda/figures/`.

### Validation Evidence

| Validation | Observed result |
|---|---|
| Notebook cells | 71 |
| Code cells | 38 |
| Markdown cells | 33 |
| Last saved execution count | 73 |
| Notebook error outputs | 0 |
| Phase 6.8 completion markers | 6/6 PASS |
| Figure inventory and readability | 34/34 PASS |
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Original commercial KPIs | Preserved |
| Original logistics KPIs | Preserved |
| Source observations removed | 0 |
| Source observations modified | 0 |
| Hypothesis tests performed | 0 |
| Predictive models trained | 0 |

The existing KPI reconciliation report was unchanged during the Phase 6.8 implementation.

### Analytical Limitations

- IQR flags represent unusual observations rather than confirmed data quality errors.
- Global IQR fences do not account for product-specific price distributions or shipping-mode-specific expectations.
- Profit-based features contribute directly to the outlier selection rule. Consequently, observed loss concentration is partly related to the classification methodology and does not establish independent predictive risk.
- Statistical unusual-value classifications cannot replace business-defined fulfillment criteria.
- Correlation does not establish causation, statistical independence, statistical significance, or predictive performance.
- Related commercial measures and mathematically derived variables may exhibit strong associations.
- Repeated values, extreme observations, product composition, and reporting-period differences may influence correlation coefficients.
- Recorded commercial amounts include cancelled-order items and are expressed in source units.
- Historical calendar coverage does not establish complete source capture.
- Fresh-kernel reproducibility and comprehensive publication privacy review remain part of Phase 6.10.


## Phase 6.9 — Business Insight Register and Consolidated Findings

### Objective

Transform validated SQL and Python exploratory analytical results into traceable business insights, descriptive interpretations, analytical limitations, and recommended investigation priorities.

### Deliverables

| Artifact | Purpose |
|---|---|
| `reports/eda/insight_log.md` | Detailed business insight register |
| `reports/eda/eda_findings.md` | Consolidated EDA findings and investigation priorities |

The existing analytical implementation, KPI reconciliation report, and 34 analytical figures were reused without modification.

### Implementation

The business documentation was developed through the following substeps:

- 6.9A — Insight register structure and logistics insights.
- 6.9B — Commercial performance and profitability insights.
- 6.9C — Temporal and order composition insights.
- 6.9D — Outlier and descriptive correlation insights.
- 6.9E — Consolidated EDA findings report.
- 6.9F — Evidence validation, interpretation review, and documentation.

### Business Insight Coverage

| Insight group | Identifier range | Insights |
|---|---|---:|
| Logistics and fulfillment | LOG-01–LOG-06 | 6 |
| Commercial performance and profitability | COM-01–COM-08 | 8 |
| Temporal and order composition | TMP-01–TMP-06 | 6 |
| Outlier and unusual values | OUT-01–OUT-04 | 4 |
| Descriptive correlations | COR-01–COR-04 | 4 |
| Total | | 28 |

Each insight contains eight required components:

1. Investigation priority.
2. Business question.
3. Supporting evidence.
4. Interpretation.
5. Business relevance.
6. Analytical limitations.
7. Recommended action.
8. Evidence references.

The register contains 18 high-priority and 10 medium-priority investigation recommendations.

Priority assignments are qualitative business investigation recommendations rather than validated statistical risk scores.

### Consolidated Findings

The principal business findings include:

- An overall late fulfillment rate of 57.3127% among eligible orders.
- Different operational investigation priorities based on fulfillment rates, absolute late-order counts, and delay severity.
- Negative-profit observations offsetting 49.4691% of positive recorded profit.
- Eight product groups contributing 84.7233% of recorded sales.
- A 71.0039% decrease in recorded sales alongside a 23.2153% increase in order counts between September 2017 and January 2018.
- A substantial transition toward single-item and single-unit orders during the final observed reporting months.
- Lower-profit-tail observations contributing 84.5644% of absolute negative profit.
- The distinction between statistical unusual-value screening and business-defined fulfillment performance monitoring.

### Automated Numerical Evidence Audit

Selected written numerical values were compared against the existing reconciled SQL–Python KPI report.

| Audit category | Passed comparisons |
|---|---:|
| Overall logistics — findings report | 10 |
| LOG-01 evidence | 9 |
| LOG-06 evidence | 3 |
| Shipping-mode evidence | 12 |
| Overall commercial — findings report | 8 |
| COM-01 evidence | 10 |
| Monthly findings report | 20 |
| TMP-04 monthly evidence | 15 |
| Selected temporal calculations | 6 |
| Total | 93 |

All 93 selected comparisons passed.

Comparisons accounted for the displayed numerical precision of written financial amounts, percentages, and operational measures.

The temporary audit script performed read-only validation and remained outside the project repository.

### Saved-Notebook Evidence Review

The uploaded analytical notebook and both business documentation artifacts were reviewed across eight analytical categories.

| Evidence category | Review result |
|---|---|
| Logistics delay severity | PASS |
| Sales concentration | PASS |
| Profitability decomposition | PASS |
| Discount and dimensional performance | PASS |
| Temporal analysis | PASS |
| Commercial outlier analysis | PASS |
| Logistics unusual-value analysis | PASS |
| Descriptive correlations | PASS |

The Dell Laptop product identifier (1351), item population of 442 records, 100% IQR flag rate, and positive aggregate recorded profit were confirmed against saved Phase 6.8C notebook outputs.

No numerical discrepancies requiring correction were identified in the reviewed evidence.

The evidence review also confirmed the preservation of analytical grain, denominator definitions, financial amount semantics, comparable reporting periods, outlier limitations, and descriptive correlation interpretation.

### Validation Summary

| Validation measure | Observed result |
|---|---|
| Unique business insights | 28 |
| Required insight components | 224/224 PASS |
| High-priority insights | 18 |
| Medium-priority insights | 10 |
| Insight register evidence paths | 31 |
| Findings report evidence paths | 27 |
| Missing referenced files | 0 |
| Findings report main sections | 9 |
| Business insight cross-references | 28/28 PASS |
| Selected automated numerical comparisons | 93/93 PASS |
| Saved-notebook evidence review categories | 8/8 PASS |
| Analytical limitations review | PASS |
| Existing SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Existing analytical figures | 34 |
| Existing notebook cells | 71 |
| Existing notebook code cells | 38 |
| Saved notebook error outputs | 0 |
| Existing analytical artifact integrity | PASS |

The analytical checkpoint used for the business evidence review is Git commit `34b6187`.

### Validation Scope and Limitations

The automated numerical evidence audit covers selected written claims. The saved-notebook evidence review supplements the automated audit through direct inspection of existing analytical outputs.

Neither activity constitutes an independent re-execution of the complete analytical pipeline or a comprehensive automated verification of every written sentence.

The findings remain descriptive and do not establish causation, statistical significance, future performance, or estimated intervention effectiveness.

No new SQL queries, analytical notebook cells, figures, dependencies, statistical models, or predictive models were introduced during this milestone.


## Phase 6.10 — Final EDA Validation and Documentation

### Objective

Verify the reproducibility, numerical consistency, analytical artifact integrity, and selected privacy requirements of the completed EDA implementation.

### Environment and Offline Tests

The existing project virtual environment used Python 3.13.13. Dependency validation reported no broken requirements.

| Dependency | Validated version |
|---|---|
| pandas | 3.1.1 |
| NumPy | 2.5.4 |
| Matplotlib | 3.11.2 |
| psycopg | 3.3.9 |
| python-dotenv | 1.2.4 |
| ipykernel | 7.4.0 |
| pytest | 9.2.0 |

Database integration, recovery, and incremental-load test flags remained disabled. The targeted offline tests were executed with:

```cmd
python -m pytest tests/test_eda_extraction.py tests/test_eda_kpis.py -v
```

All 39 tests passed in 2.58 seconds (13 extraction and 26 KPI tests).

### Fresh-Kernel Reproducibility

The EDA notebook was executed from a restarted kernel using the existing project environment and populated PostgreSQL warehouse. All 38 code cells executed sequentially with execution counts 1–38 and zero saved errors. The notebook contained 71 cells (33 Markdown, 38 code). All 71 source cells matched the committed baseline `fb51bc8` without source changes.

### Final KPI and Analytical Artifact Validation

| Validation | Actual result |
|---|---|
| Offline EDA tests | 39/39 PASS |
| Fresh-kernel execution | 38/38 PASS |
| Reconciliation report dimensions | 4,853 rows × 10 columns |
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Duplicate comparison keys | 0 |
| Missing or additional comparison keys | 0 |
| Numeric comparisons | 4,814 |
| NULL parity comparisons | 39/39 PASS |
| Numerical tolerance violations | 0 |
| Maximum commercial financial difference | 0.00002358 |
| Analytical figure readability | 34/34 PASS |
| Selected written numerical comparisons | 93/93 PASS |

The regenerated reconciliation report contained 474 changed rows: 474 SQL values and 466 absolute differences changed within the commercial domain. Python values, comparison keys, tolerance definitions, and validation statuses were unchanged. The maximum financial difference was 23.58% of the absolute financial tolerance of 0.0001 source amount units. These small differences are consistent with floating-point aggregation behavior; the precise aggregation order was not independently measured. Git reported no figure content changes.

### Privacy Screening and Remediation

The initial screening examined 143 tracked files, including 109 text files and three notebooks. No prohibited tracked paths, exact current local password matches, or unreadable files were identified.

Targeted remediation removed individual transaction-example display statements and 20 saved output objects from profiling notebook cells 26, 40, 43, and 46. Local paths were redacted in profiling notebook cells 3, 4, 74, and 77 and warehouse design notebook cell 2. Profiling Markdown cells 27, 41, and 47 were sanitized. The remaining 11 notebook output candidates were classified as schema metadata or aggregate summaries based on source expressions and structural diagnostics. The credential candidate in `tests/test_etl_config.py` was reviewed in a mocked database connection context and did not match the current local password. The 34 embedded EDA images matched the previously reviewed image fingerprint.

Final screening found no prohibited tracked paths, exact current local password matches, unreadable files, EDA sensitive text-pattern matches, or local path candidates in the screened notebook text. The modified historical profiling code passed syntax validation but was not re-executed. Local paths may reappear if historical notebooks are rerun; outputs must be reviewed before publication.

### Historical Exposure and Publication Restriction

The historical Git path assessment identified 151 unique paths and no prohibited path candidates under the applied rules. However, the earlier committed profiling notebook retains 20 targeted output objects and individual-order financial documentation. Current-file sanitization does not remove earlier commits. No Git history rewrite or force push was performed.

Public repository clearance remains pending historical exposure remediation. Keep development private until appropriate remediation and publication safety verification are complete. Screening is not exhaustive historical secret detection or comprehensive privacy certification.

### Validation Scope and Phase 7 Handoff

Temporary local audit scripts supplemented the committed tests and analytical implementation; they are not committed reproducibility tools. Figure decoding does not independently validate every plotted value. Selected numerical audits and structural privacy screening do not establish exhaustive verification of every written claim or sensitive value. The guarded read-only transaction does not replace a dedicated least-privilege database account.

No statistical modelling, forecasting, predictive analysis, warehouse rebuilding, or database loading was introduced in this milestone. The next development phase reuses the validated analytical layer for Power BI semantic modelling, DAX measures, four reporting pages, and SQL–DAX reconciliation.

See `docs/architecture/phase6_completion.md` for the exit gate and outstanding release restrictions.
