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
