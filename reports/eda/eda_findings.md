# ShipSense 360 — Exploratory Data Analysis Findings

**Project:** Supply Chain Intelligence and Business Analytics Platform

**Version:** V3.0

**Development phase:** Phase 6 — Exploratory Data Analysis

**Analysis type:** Descriptive business analytics

## 1. Executive Summary

ShipSense 360 provides an integrated analytical perspective on historical supply chain fulfillment, recorded commercial performance, profitability, transaction composition, and unusual numerical observations.

The exploratory data analysis was conducted using validated PostgreSQL analytical marts and Python analytical workflows, preserving the respective logistics and commercial analytical grains.

The analysis identifies five principal business findings:

1. **Fulfillment reliability requires focused investigation.** Approximately 57.31% of eligible orders exceeded their scheduled shipping duration. First Class exhibits the highest late fulfillment rate, while Second Class contributes all observed severe late orders.

2. **Positive overall recorded profitability conceals substantial negative-profit contributions.** Negative-profit observations offset approximately 49.47% of total positive recorded profit.

3. **Recorded commercial activity is highly concentrated.** Eight of 118 product groups account for approximately 84.72% of recorded sales.

4. **A substantial transaction-composition transition occurred during the final observed order months.** Between September 2017 and January 2018, recorded sales decreased by approximately 71.00%, while order counts increased by approximately 23.22%.

5. **Statistical unusual-value screening and business-defined performance monitoring serve different purposes.** The lower profit tail accounts for approximately 84.56% of absolute negative profit, while First Class exhibits a 100% late fulfillment rate despite having no IQR outliers.

These findings support evidence-based business investigation priorities rather than causal conclusions or predictions.

## 2. Analytical Foundation

### 2.1 Analytical Populations

| Measure | Validated result |
|---|---:|
| Total orders | 65,752 |
| Eligible fulfillment orders | 62,897 |
| Cancelled orders | 2,855 |
| Order-item records | 180,519 |
| Recorded units | 384,079 |
| Product groups | 118 |
| Category groups | 51 |
| Department groups | 11 |
| Markets | 5 |
| Destination regions | 23 |
| Shipping modes | 4 |
| Customer segments | 3 |

Logistics analysis preserves order-level grain. Commercial analysis preserves order-item-level grain.

Order-level and item-level measurements are not combined through unrestricted fact-to-fact joins.

### 2.2 Historical Reporting Coverage

| Reporting dimension | Observed coverage |
|---|---|
| Order dates | January 2015–January 2018 |
| Shipping dates | January 2015–February 2018 |
| Observed order months | 37 |
| Observed shipping months | 38 |
| Full-calendar-year comparisons | 2015–2017 |
| Comparable January periods | 2015–2018 |

The 2018 order population contains only January observations. Full-year comparisons therefore exclude 2018.

Observed calendar coverage does not establish complete historical source capture.

### 2.3 Analytical Methodology

The analysis includes:

- SQL–Python KPI reconciliation.
- Descriptive numerical summaries and distributions.
- Dimensional fulfillment and commercial performance analysis.
- Sales concentration and negative-profit decomposition.
- Discount-band profitability comparisons.
- Monthly commercial and logistics analysis.
- Order composition and arithmetic sales decomposition.
- Interquartile range unusual-value screening.
- Pearson and Spearman descriptive correlations.

No statistical inference, regression, forecasting, predictive modelling, or machine learning was performed.

All validated source observations were retained.

## 3. Logistics and Fulfillment Findings

### 3.1 Overall Fulfillment Performance

| Operational KPI | Observed result |
|---|---:|
| Total orders | 65,752 |
| Eligible orders | 62,897 |
| Late orders | 36,048 |
| On-schedule orders | 11,722 |
| Early orders | 15,127 |
| Late fulfillment rate | 57.3127% |
| Cancellation rate | 4.3421% |
| Average actual shipping duration | 3.501518 days |
| Average scheduled shipping duration | 2.935625 days |
| Average duration difference | 0.565893 days |
| Total positive delay days | 58,330 |
| Severe late orders | 4,908 |

Late fulfillment rates use eligible orders as their denominator. Cancellation rates use total orders.

Severe late fulfillment is defined as an eligible order exceeding its scheduled shipping duration by at least three calendar days.

### 3.2 Shipping-Mode Investigation Priorities

| Shipping mode | Eligible orders | Late orders | Late fulfillment rate | Positive delay days |
|---|---:|---:|---:|---:|
| First Class | 9,602 | 9,602 | 100.0000% | 9,602 |
| Second Class | 12,256 | 9,803 | 79.9853% | 24,548 |
| Standard Class | 37,632 | 14,995 | 39.8464% | 22,532 |
| Same Day | 3,407 | 1,648 | 48.3710% | 1,648 |

Three complementary operational priorities emerge:

- First Class exhibits the highest late fulfillment rate.
- Second Class contributes all 4,908 severe late orders and the largest positive delay-day total.
- Standard Class contributes the largest absolute late-order count despite exhibiting the lowest late fulfillment rate.

Severe late orders represent 13.6152% of all late orders but contribute 29.4531% of positive delay days.

These observations demonstrate the importance of monitoring operational frequency, volume, and severity together.

### 3.3 Geographic and Cancellation Findings

Western Europe contributes 5,585 late orders, 9,093 positive delay days, and 783 severe late orders.

Its commercial and operational contributions make Western Europe an important area for coordinated business investigation.

Standard Class contributes 1,692 cancelled orders, representing 59.2644% of all cancellations.

Cancellation-associated commercial records include 7,754 order-item records and 16,488 recorded units.

Cancellation reasons and realized financial consequences are not established.

**Related business insights:** LOG-01, LOG-02, LOG-03, LOG-04, LOG-05, LOG-06.

**Supporting evidence:**

- `reports/eda/figures/08_shipping_mode_performance.png`
- `reports/eda/figures/09_shipping_mode_delay_severity.png`
- `reports/eda/figures/11_regional_fulfillment_performance.png`
- `reports/eda/figures/13_cancellation_performance.png`

## 4. Commercial Performance and Profitability Findings

### 4.1 Overall Recorded Commercial Performance

| Commercial measure | Observed result |
|---|---:|
| Recorded line sales | 36,784,735.01 |
| Recorded discount amount | 3,730,378.40 |
| Recorded net amount | 33,054,402.38 |
| Net recorded profit | 3,966,902.97 |
| Recorded discount-to-sales ratio | 10.1411% |
| Recorded profit-to-net ratio | 12.0011% |
| Average recorded sales per order | 559.4466 |
| Average recorded profit per order | 60.3313 |

All financial amounts are expressed in source amount units. No currency is assumed.

Recorded commercial amounts include cancelled-order items and should not automatically be interpreted as recognized revenue or realized accounting profit.

### 4.2 Portfolio Concentration

| Dimension | Total groups | Groups required to reach at least 80% of recorded sales | Recorded sales share |
|---|---:|---:|---:|
| Product | 118 | 8 | 84.7233% |
| Category | 51 | 8 | 84.8647% |
| Department | 11 | 3 | 80.7377% |

Recorded commercial activity is concentrated within a relatively small number of portfolio groups.

Product 1004 contributes 18.8384% of overall recorded sales and 19.0633% of overall net recorded profit.

These findings support focused portfolio monitoring but do not establish future demand, supplier dependency, inventory availability, or inventory-related risk.

### 4.3 Negative-Profit Decomposition

| Profit measure | Observed result |
|---|---:|
| Positive-profit item records | 145,558 |
| Zero-profit item records | 1,177 |
| Negative-profit item records | 33,784 |
| Negative-profit item rate | 18.7149% |
| Total positive recorded profit | 7,850,450.3198 |
| Absolute negative profit | 3,883,547.3458 |
| Net recorded profit | 3,966,902.9741 |
| Positive profit offset by negative profit | 49.4691% |

The overall positive recorded profit conceals a substantial negative-profit burden.

Three product groups exhibit negative aggregate recorded profit. Together, these products represent only 36 item records and approximately -1,390.63 in net recorded profit.

The limited transaction populations do not support automatic product discontinuation recommendations.

### 4.4 Department and Geographic Performance

Fan Shop contributes 46.5244% of recorded sales and 46.6310% of absolute negative profit.

Its large negative-profit contribution must therefore be interpreted alongside its substantial commercial activity.

Europe and LATAM collectively contribute approximately 57.4967% of recorded sales.

Western Europe contributes approximately 5.894 million in recorded sales, 625,446 in net recorded profit, and 629,910 in absolute negative profit.

The combined geographic findings support coordinated commercial and fulfillment monitoring but do not establish that late fulfillment caused commercial losses.

### 4.5 Discount and Customer Segment Performance

Average recorded profit per item decreases from 26.6666 in the zero-discount population to 19.1342 in the highest reported discount band.

However, negative-profit rates and recorded profit-to-net ratios do not exhibit consistently monotonic patterns across discount bands.

Consumer represents the largest customer segment, contributing 51.9123% of recorded sales and 52.2697% of net recorded profit.

The difference between the highest and lowest segment profit-to-net ratios is only 0.2901 percentage points.

These findings demonstrate that commercial contribution, transaction composition, and profitability efficiency should be evaluated separately.

**Related business insights:** COM-01, COM-02, COM-03, COM-04, COM-05, COM-06, COM-07, COM-08.

**Supporting evidence:**

- `reports/eda/figures/14_overall_commercial_performance.png`
- `reports/eda/figures/18_sales_concentration_pareto.png`
- `reports/eda/figures/19_negative_profit_concentration.png`
- `reports/eda/figures/20_discount_band_profitability.png`
- `reports/eda/figures/21_market_commercial_performance.png`
- `reports/eda/figures/22_regional_commercial_performance.png`
- `reports/eda/figures/23_customer_segment_commercial_performance.png`

## 5. Temporal and Order Composition Findings

### 5.1 Monthly Commercial Transition

| Order month | Orders | Item records | Recorded units | Approximate recorded sales |
|---|---:|---:|---:|---:|
| September 2017 | 1,723 | 5,189 | 10,502 | 1,143,775 |
| October 2017 | 2,101 | 2,255 | 2,490 | 1,073,994 |
| November 2017 | 2,055 | 2,055 | 2,055 | 626,914 |
| December 2017 | 2,124 | 2,124 | 2,124 | 503,911 |
| January 2018 | 2,123 | 2,123 | 2,123 | 331,650 |

September 2017 exhibits the highest monthly recorded sales, while January 2018 exhibits the lowest monthly recorded sales and net recorded profit.

Between these two periods:

- Recorded sales decreased by approximately 71.00%.
- Order counts increased by approximately 23.22%.
- Average recorded sales per order decreased from 663.8277 to 156.2177.

The observed decline cannot be understood from order counts alone.

### 5.2 Basket-Size Transition

Across November 2017–January 2018, all 6,302 observed orders contain one item record and one recorded unit.

This composition differs substantially from the earlier multi-item and multi-unit order structure.

Recorded sales changes were examined using the following arithmetic identity:

Recorded sales = Orders × Items per order × Units per item × Recorded sales per unit.

The decomposition provides a descriptive explanation of how recorded commercial totals changed without estimating causal effects.

### 5.3 Growth and Monthly Monitoring

| Recorded sales growth measure | Observed result |
|---|---|
| Largest month-over-month increase | March 2015: 13.4026% |
| Largest month-over-month decrease | November 2017: -41.6278% |
| Largest year-over-year increase | September 2017: 14.1040% |
| Largest year-over-year decrease | January 2018: -67.7915% |

The largest observed decreases occur near the end of the historical order-date coverage.

The underlying cause of the transaction-composition transition remains undetermined. The available evidence does not establish changes in customer demand, market conditions, or source-system processes.

Monthly logistics indicators should be evaluated alongside eligible-order counts and positive delay-day contributions. Combined reporting-period rates must preserve their validated weighted denominators.

**Related business insights:** TMP-01, TMP-02, TMP-03, TMP-04, TMP-05, TMP-06.

**Supporting evidence:**

- `reports/eda/figures/24_monthly_commercial_performance.png`
- `reports/eda/figures/25_monthly_commercial_growth.png`
- `reports/eda/figures/26_monthly_logistics_performance.png`
- `reports/eda/figures/27_monthly_order_composition.png`
- `reports/eda/figures/28_recorded_sales_change_decomposition.png`
- `reports/eda/figures/29_product_mix_transition.png`

## 6. Outlier and Descriptive Correlation Findings

### 6.1 Commercial Unusual-Value Screening

Eight commercial numerical features were evaluated using feature-specific 1.5 × IQR fences.

| Measure | Observed result |
|---|---:|
| Commercial item records | 180,519 |
| Feature-level IQR flags | 48,258 |
| Unique flagged records | 30,034 |
| Overall flagged record rate | 16.6376% |
| Records with multiple flags | 15,654 |
| Lower-profit-tail records | 13,727 |
| Lower-tail share of all item records | 7.6042% |
| Lower-tail share of absolute negative profit | 84.5644% |

The complete IQR-flagged population accounts for 90.7798% of absolute negative profit.

The lower profit tail contributes 3,284,098.0359 source amount units in absolute negative profit.

These findings identify an important population for financial investigation.

However, profit and profit-ratio features directly contribute to the flagging methodology. The observed loss concentration therefore does not establish independent predictive risk.

### 6.2 Logistics Unusual Values

| Measure | Observed result |
|---|---:|
| Eligible orders | 62,897 |
| Unique IQR-flagged orders | 12,518 |
| Early-tail outliers | 7,610 |
| Late-tail outliers | 4,908 |
| Late orders within IQR fences | 31,140 |
| Overall logistics IQR flag rate | 19.9024% |

First Class exhibits a 100% late fulfillment rate but has no statistical IQR outliers.

Standard Class early-tail observations represent orders fulfilled two calendar days earlier than their scheduled duration.

Statistical unusual-value screening cannot replace operational KPI monitoring.

### 6.3 Numerical Associations

| Selected relationship | Pearson | Spearman |
|---|---:|---:|
| Recorded line sales and recorded net amount | 0.9897 | 0.9863 |
| Recorded item profit and reported profit ratio | 0.8237 | 0.8080 |
| Quantity and recorded unit price | -0.4762 | -0.6151 |
| Recorded net amount and recorded item profit | 0.1335 | 0.4413 |
| Recorded line sales and recorded item profit | 0.1318 | 0.4363 |
| Recorded item profit and reported discount rate | -0.0186 | -0.0537 |

Several strong correlations occur between mathematically related or commercially related measures.

Sales and profit exhibit larger rank-based associations than linear associations, demonstrating the importance of evaluating both transaction value and recorded profitability.

Near-zero aggregate discount correlations do not establish independence or absence of a discount effect.

The negative association between quantity and unit price does not estimate price elasticity.

**Related business insights:** OUT-01, OUT-02, OUT-03, OUT-04, COR-01, COR-02, COR-03, COR-04.

**Supporting evidence:**

- `reports/eda/figures/30_commercial_iqr_outliers.png`
- `reports/eda/figures/31_commercial_outlier_business_impact.png`
- `reports/eda/figures/32_logistics_iqr_and_delay_severity.png`
- `reports/eda/figures/33_commercial_pearson_spearman_correlations.png`
- `reports/eda/figures/34_logistics_pearson_spearman_correlations.png`

## 7. Recommended Business Investigation Priorities

| Investigation area | Suggested action | Priority |
|---|---|---|
| First Class fulfillment reliability | Investigate scheduling expectations, duration definitions, and repeated one-day late fulfillment. | High |
| Second Class delay severity | Investigate dispatch and fulfillment processes associated with severe late orders. | High |
| Standard Class fulfillment volume | Review high-volume operational segments contributing substantial late-order counts. | High |
| Western Europe performance | Coordinate commercial and operational investigations using conformed geographic dimensions. | High |
| Negative-profit concentration | Review large negative-profit observations and supporting transaction context. | High |
| Product portfolio concentration | Monitor major sales-contributing products and obtain additional inventory and supplier evidence. | High |
| Late-2017 transaction transition | Investigate changes in recorded basket composition, product mix, and source-system practices. | High |
| Discount performance | Compare profitability within comparable product and transaction populations. | Medium |
| Cancellation monitoring | Investigate cancellation reasons and associated operational characteristics. | Medium |
| Customer segment performance | Monitor commercial contribution and profitability efficiency separately. | Medium |

These priorities are qualitative investigation recommendations.

They do not represent validated risk scores, estimated financial savings, implementation commitments, or guaranteed business improvements.

### Downstream Dashboard Implications

The validated findings support the following reporting themes for subsequent Power BI development:

- Executive-level commercial and operational KPIs.
- Fulfillment reliability, cancellation, and delay severity.
- Product, department, geographic, and customer-segment commercial performance.
- Profitability, negative-profit concentration, and temporal performance.

Dashboard measures must preserve the validated KPI definitions, analytical grains, date semantics, and financial amount terminology.

Final dashboard structure and DAX implementation belong to Phase 7.

## 8. Analytical Limitations

The findings must be interpreted within the following constraints:

| Limitation | Interpretation requirement |
|---|---|
| Historical observational data | Do not establish causal relationships or future performance. |
| Financial amount semantics | Recorded amounts are not necessarily recognized revenue or realized accounting profit. |
| Cancelled-order commercial records | Remain included according to the validated commercial KPI contract. |
| Calendar-day fulfillment duration | Does not represent precise elapsed-time or last-mile delivery measurements. |
| Historical reporting coverage | Consecutive observed months do not establish complete source capture. |
| Partial-year comparisons | January 2018 must not be compared directly with full-calendar-year totals. |
| Global IQR screening | Unusual values are not automatically errors or undesirable business observations. |
| Profit-based outlier selection | Observed loss concentration is partly related to the classification methodology. |
| Correlation interpretation | Associations do not establish causation, independence, significance, or predictive performance. |
| Mathematical dependencies | Derived variables and related commercial measures may exhibit structural associations. |
| Population composition | Product, market, shipping-mode, and reporting-period differences may influence aggregate patterns. |
| Missing business context | Inventory, supplier, detailed cost, cancellation-reason, and customer-behaviour evidence are insufficient for broader business conclusions. |

The project is intentionally restricted to descriptive supply chain intelligence and business analytics.

Statistical modelling and machine learning remain separate development projects.

## 9. Validation and Evidence Traceability

### 9.1 Analytical Validation

| Validation measure | Observed result |
|---|---|
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Monthly KPI comparisons | 925/925 PASS, included in the overall reconciliation |
| Numerical features used for outlier and correlation analysis | 11 |
| Correlation matrices | 4 validated |
| Unique feature pairs | 31 |
| Unique pair coefficients reconciled | 62 |
| Matrix cells independently reconciled | 146 |
| Maximum correlation reconciliation difference | 2.176 × 10^-14 |
| Validated analytical figures | 34 |
| Source observations removed during EDA | 0 |
| Source observations modified during EDA | 0 |
| Hypothesis tests performed | 0 |
| Predictive models trained | 0 |

### 9.2 Business Insight Register Coverage

| Insight group | Documented insights |
|---|---:|
| Logistics and fulfillment | 6 |
| Commercial performance and profitability | 8 |
| Temporal and order composition | 6 |
| Outlier and unusual values | 4 |
| Descriptive correlations | 4 |
| Total | 28 |

The business insight register contains 18 high-priority and 10 medium-priority investigation recommendations.

All 224 required insight components and 31 unique evidence-reference paths passed structural and file-existence validation.

These document checks do not independently establish the numerical accuracy of every written statement.

### 9.3 Supporting Analytical Artifacts

- `notebooks/eda.ipynb` — Analytical implementation, calculations, visualizations, and validation evidence.
- `reports/eda/kpi_reconciliation.csv` — SQL–Python KPI comparison results.
- `reports/eda/insight_log.md` — Detailed register of business questions, numerical evidence, interpretations, limitations, and recommended actions.
- `docs/architecture/eda_runbook.md` — Technical implementation and analytical methodology.
- `docs/data_dictionary/business_kpi_dictionary.md` — Validated business KPI definitions.

The analytical implementation through Phase 6.8 is version-controlled under Git commit `34b6187`.

The selected numerical evidence audit passed all 93 comparisons against the reconciled SQL–Python KPI evidence.

The saved-notebook evidence review covered eight analytical categories and confirmed the selected numerical findings, product identifiers, business interpretations, and analytical limitations. No discrepancies requiring numerical correction were identified.

Fresh-kernel execution completed successfully across all 38 code cells with zero saved execution errors. All 4,853 SQL–Python KPI comparisons and 93 selected written numerical evidence comparisons continued to pass.

Current-file privacy screening and targeted notebook remediation were completed within the documented review scope. Historical Git commits retain individual-order information; public repository clearance remains pending appropriate historical exposure remediation.

See `docs/architecture/phase6_completion.md` for final technical validation evidence, limitations, and the Phase 7 handoff.

### Conclusion

ShipSense 360 demonstrates how validated warehouse data, SQL analytics, and Python exploratory analysis can be transformed into traceable business insights.

The findings identify operational reliability concerns, substantial negative-profit contributions, concentrated commercial activity, and a significant historical transaction-composition transition.

These results establish an evidence-based foundation for subsequent business intelligence reporting while preserving analytical limitations and avoiding unsupported causal or predictive conclusions.
