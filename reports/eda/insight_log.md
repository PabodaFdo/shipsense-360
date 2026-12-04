# ShipSense 360 — Business Insight Log

## 1. Purpose

This insight register consolidates validated analytical findings from the ShipSense 360 Supply Chain Intelligence and Business Analytics Platform V3.0.

The register translates descriptive analytical evidence into business interpretations, investigation priorities, and recommended follow-up actions.

All insights are derived from the validated PostgreSQL analytical marts, SQL business analysis, and Python exploratory data analysis.

## 2. Analytical Foundation

| Component | Validated population |
|---|---:|
| Total orders | 65,752 |
| Eligible fulfillment orders | 62,897 |
| Order-item records | 180,519 |
| Recorded units | 384,079 |
| Product groups | 118 |
| Category groups | 51 |
| Department groups | 11 |
| Markets | 5 |
| Destination regions | 23 |
| Shipping modes | 4 |
| Customer segments | 3 |
| SQL–Python KPI reconciliation checks | 4,853 |

### Reporting Coverage

- Order-date coverage: January 2015–January 2018.
- Shipping-date coverage: January 2015–February 2018.
- Full-calendar-year comparisons: 2015–2017.
- Comparable January periods: 2015–2018.

Observed calendar coverage does not establish complete source capture.

### Analytical Rules

- Logistics metrics preserve order-level grain.
- Commercial metrics preserve order-item-level grain.
- Late fulfillment rates use eligible orders as their denominator.
- Cancellation rates use total orders as their denominator.
- Recorded commercial amounts include cancelled-order items.
- Financial amounts are expressed in source amount units.
- Unusual observations are retained rather than automatically removed.
- Findings are descriptive and do not establish causation or predictive performance.

## 3. Insight Register Methodology

Each insight contains:

- A unique insight identifier.
- A business question.
- Validated numerical evidence.
- An evidence-based interpretation.
- Business relevance.
- Analytical limitations.
- Recommended investigation actions.
- Supporting analytical references.
- A suggested investigation priority.

### Priority Definitions

| Priority | Definition |
|---|---|
| High | Observed findings with substantial financial or operational relevance that warrant focused investigation. |
| Medium | Findings that support targeted monitoring or further descriptive investigation. |
| Low | Contextual observations that improve analytical understanding or reporting quality. |

Priority assignments represent qualitative investigation recommendations rather than validated risk scores or estimates of intervention effectiveness.

## 4. Logistics and Fulfillment Insights

### LOG-01 — Overall Late Fulfillment Performance

**Priority:** High

**Business question**

How frequently do eligible orders exceed their scheduled shipping duration?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Total orders | 65,752 |
| Eligible orders | 62,897 |
| Late orders | 36,048 |
| On-schedule orders | 11,722 |
| Early orders | 15,127 |
| Late fulfillment rate | 57.3127% |
| Average actual shipping duration | 3.501518 days |
| Average scheduled shipping duration | 2.935625 days |
| Average duration difference | 0.565893 days |

**Interpretation**

More than half of eligible orders exceeded their scheduled shipping duration. The average actual shipping duration also exceeded the average scheduled duration.

**Business relevance**

Fulfillment reliability is an important operational monitoring priority. The observed late fulfillment rate provides a baseline for evaluating shipping-mode and regional performance.

**Limitations**

The fulfillment measures use calendar-day durations and the validated eligibility rules. The analysis does not establish the causes of late fulfillment or directly measure customer satisfaction.

**Recommended action**

Investigate late fulfillment by shipping mode, destination region, and reporting period. Review both late-order frequency and delay magnitude.

**Evidence references**

- `reports/eda/kpi_reconciliation.csv`
- `notebooks/eda.ipynb` — Phases 6.3 and 6.5
- `reports/eda/figures/08_shipping_mode_performance.png`

### LOG-02 — First Class Fulfillment Reliability

**Priority:** High

**Business question**

Which shipping mode exhibits the highest observed late fulfillment rate?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| First Class eligible orders | 9,602 |
| First Class late orders | 9,602 |
| Late fulfillment rate | 100.0000% |
| Positive delay days | 9,602 |
| Average delay among late orders | 1.0000 day |

**Interpretation**

Every eligible First Class order exceeded its scheduled shipping duration by one calendar day in the observed dataset.

**Business relevance**

The uniform late fulfillment pattern warrants focused investigation of First Class scheduling expectations, operational processes, and source-system recording rules.

**Limitations**

The observed pattern does not establish whether scheduling policy, operational execution, or data generation and recording practices caused the results.

**Recommended action**

Review First Class service expectations and duration definitions. Validate operational timestamps and investigate whether the repeated one-day difference reflects a systematic process or recording pattern.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.5
- `reports/eda/figures/08_shipping_mode_performance.png`
- `reports/eda/figures/09_shipping_mode_delay_severity.png`

### LOG-03 — Second Class Severe Delay Concentration

**Priority:** High

**Business question**

Which shipping mode contributes the greatest severe late fulfillment burden?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Second Class eligible orders | 12,256 |
| Second Class late orders | 9,803 |
| Late fulfillment rate | 79.9853% |
| Severe late orders | 4,908 |
| Severe share of Second Class late orders | 50.0663% |
| Second Class positive delay days | 24,548 |
| Severe positive delay days | 17,180 |
| Second Class share of overall positive delay days | 42.0847% |

Severe late fulfillment is defined as an eligible order exceeding its scheduled shipping duration by at least three calendar days.

**Interpretation**

All observed severe late orders belong to Second Class. Approximately half of Second Class late orders meet the severe delay definition.

**Business relevance**

Second Class is a major investigation priority when considering the magnitude of fulfillment delays rather than late-order frequency alone.

**Limitations**

The severe delay threshold is a project-defined descriptive classification. The available observations do not establish the operational causes or financial costs of the delays.

**Recommended action**

Investigate Second Class dispatch, scheduling, and fulfillment processes. Compare delay severity across destination regions and reporting periods.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.5 and 6.8D
- `reports/eda/figures/09_shipping_mode_delay_severity.png`
- `reports/eda/figures/32_logistics_iqr_and_delay_severity.png`

### LOG-04 — Standard Class Late-Order Volume

**Priority:** High

**Business question**

Can a shipping mode with a comparatively lower late fulfillment rate still contribute substantial operational delay volume?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Standard Class eligible orders | 37,632 |
| Standard Class late orders | 14,995 |
| Standard Class late fulfillment rate | 39.8464% |
| Share of all late orders | 41.5973% |
| Positive delay days | 22,532 |

**Interpretation**

Standard Class has the lowest observed late fulfillment rate among the four shipping modes. However, its larger order population produces the highest absolute late-order count.

**Business relevance**

Prioritizing shipping modes using percentages alone may overlook substantial operational volumes.

**Limitations**

The analysis does not quantify the financial cost of individual delays or establish the achievable improvement from operational changes.

**Recommended action**

Monitor late-order counts alongside late fulfillment rates. Investigate high-volume Standard Class regions and processes where reducing delays could affect a substantial number of orders.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.5
- `reports/eda/figures/08_shipping_mode_performance.png`
- `reports/eda/figures/09_shipping_mode_delay_severity.png`

### LOG-05 — Regional Fulfillment Investigation Priority

**Priority:** High

**Business question**

Which destination regions contribute substantial absolute late fulfillment and delay burdens?

**Supporting evidence**

| Measure | Western Europe |
|---|---:|
| Late orders | 5,585 |
| Positive delay days | 9,093 |
| Severe late orders | 783 |
| Second Class positive delay days | 3,849 |

**Interpretation**

Western Europe contributes the highest observed regional late-order count and positive delay-day total. Its Second Class population also contributes substantial delay severity.

**Business relevance**

Combining regional analysis with shipping-mode performance identifies more specific operational investigation priorities than overall market averages.

**Limitations**

Regional volumes and shipping-mode composition influence absolute delay contributions. The results do not establish geographic or logistical causes.

**Recommended action**

Review Western Europe fulfillment performance by shipping mode, with particular attention to Second Class delay severity. Compare both rates and absolute delay volumes before selecting operational interventions.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.5
- `reports/eda/figures/11_regional_fulfillment_performance.png`
- `reports/eda/figures/12_region_mode_performance_heatmap.png`

### LOG-06 — Cancellation Monitoring

**Priority:** Medium

**Business question**

How frequently are orders cancelled, and where are cancellations concentrated?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Total orders | 65,752 |
| Cancelled orders | 2,855 |
| Overall cancellation rate | 4.3421% |
| Standard Class cancelled orders | 1,692 |
| Standard Class share of cancelled orders | 59.2644% |
| Commercial items associated with cancelled orders | 7,754 |
| Recorded units associated with cancelled orders | 16,488 |

**Interpretation**

Standard Class contributes the largest number of cancelled orders. Cancellation-related commercial records remain included in the recorded commercial measures under the validated analytical definitions.

**Business relevance**

Cancellation monitoring provides a separate operational perspective that should not be combined directly with eligible-order fulfillment rates.

**Limitations**

Cancellation reasons and realized financial effects are not established. Recorded commercial amounts associated with cancelled orders do not necessarily represent recognized revenue or realized financial losses.

**Recommended action**

Investigate cancellation reasons and patterns by shipping mode, market, and reporting period. Obtain additional operational and accounting evidence before estimating financial consequences.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.5
- `reports/eda/figures/13_cancellation_performance.png`
- `docs/data_dictionary/business_kpi_dictionary.md`

## 5. Commercial Performance and Profitability Insights

### COM-01 — Overall Commercial Performance

**Priority:** High

**Business question**

What is the overall recorded commercial performance of the historical analytical population?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Order-item records | 180,519 |
| Recorded units | 384,079 |
| Total recorded line sales | 36,784,735.01 |
| Total recorded discount amount | 3,730,378.40 |
| Total recorded net amount | 33,054,402.38 |
| Net recorded profit | 3,966,902.97 |
| Recorded discount-to-sales ratio | 10.1411% |
| Recorded profit-to-net ratio | 12.0011% |
| Average recorded sales per order | 559.4466 |
| Average recorded profit per order | 60.3313 |

Financial amounts are expressed in source amount units and displayed at rounded precision.

**Interpretation**

The historical commercial population exhibits positive overall recorded profitability. However, aggregate profitability does not reveal the distribution of positive and negative profit across individual items, products, or reporting periods.

**Business relevance**

The overall commercial measures provide a validated baseline for evaluating dimensional performance, profitability concentration, discount patterns, and temporal changes.

**Limitations**

Recorded commercial amounts include cancelled-order items. The source does not establish recognized revenue, realized accounting profit, or an applicable currency.

Recorded amounts are preserved rather than reconstructed from reported rates.

**Recommended action**

Monitor recorded sales, net amounts, discounts, and profitability together. Supplement overall performance measures with dimensional profitability and negative-profit analysis.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.3 and 6.6A
- `reports/eda/kpi_reconciliation.csv`
- `reports/eda/figures/14_overall_commercial_performance.png`
- `docs/data_dictionary/business_kpi_dictionary.md`

### COM-02 — Product Sales Concentration

**Priority:** High

**Business question**

How concentrated are recorded sales across the product portfolio?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Total product groups | 118 |
| Products required to reach at least 80% of recorded sales | 8 |
| Share of product groups represented by these eight products | 6.7797% |
| Recorded sales share of the eight products | 84.7233% |
| Top 10 product sales share | 89.9757% |
| Products required to reach at least 90% of recorded sales | 11 |
| Products required to reach at least 95% of recorded sales | 24 |

Product 1004, Field & Stream Sportsman 16 Gun Fire Safe, contributes 18.8384% of overall recorded sales and 19.0633% of overall net recorded profit.

**Interpretation**

Recorded sales are highly concentrated within a relatively small number of product groups. Eight of the 118 products account for more than four-fifths of recorded sales.

The observed distribution is not a literal 80/20 relationship. The required product share is substantially smaller than 20%.

**Business relevance**

Product concentration supports targeted commercial monitoring and portfolio-level investigation. Performance changes within major products may have substantial relevance to overall historical commercial totals.

**Limitations**

Historical sales concentration does not establish future demand, inventory availability, supplier dependency, or the financial consequences of product disruptions.

The analysis does not provide inventory turnover or stockout measures.

**Recommended action**

Monitor the sales and profitability of high-contribution products. Obtain inventory, supplier, and availability information before making procurement or inventory allocation decisions.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.6B and 6.6C
- `reports/eda/figures/15_product_commercial_performance.png`
- `reports/eda/figures/18_sales_concentration_pareto.png`

### COM-03 — Negative-Profit Burden

**Priority:** High

**Business question**

To what extent do negative-profit observations offset positive recorded profit?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Positive-profit item records | 145,558 |
| Zero-profit item records | 1,177 |
| Negative-profit item records | 33,784 |
| Negative-profit item rate | 18.7149% |
| Total positive recorded profit | 7,850,450.3198 |
| Absolute negative profit | 3,883,547.3458 |
| Net recorded profit | 3,966,902.9741 |
| Positive profit offset by negative profit | 49.4691% |

The net recorded profit is reconciled as total positive recorded profit minus absolute negative profit.

**Interpretation**

Approximately 18.7% of commercial item records have negative recorded profit. The magnitude of those negative observations offsets approximately half of the positive recorded profit.

Positive aggregate profitability therefore conceals a substantial underlying negative-profit burden.

**Business relevance**

Monitoring net recorded profit alone can obscure the magnitude and frequency of negative-profit observations.

Separate loss-frequency and loss-magnitude measures improve commercial performance visibility.

**Limitations**

Negative recorded profit does not necessarily represent an accounting loss, an avoidable expense, or a recoverable amount.

The source does not establish the cost structure or business processes responsible for individual negative-profit observations.

**Recommended action**

Track negative-profit item rates, absolute negative profit, and profit-offset percentages alongside net recorded profit.

Investigate products and departments with substantial negative-profit contributions before proposing commercial interventions.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.4 and 6.6D
- `reports/eda/figures/06_recorded_profit_distribution.png`
- `reports/eda/figures/19_negative_profit_concentration.png`

### COM-04 — Product-Level Profitability

**Priority:** Medium

**Business question**

Which products exhibit negative aggregate recorded profitability, and how large are their observed populations?

**Supporting evidence**

| Product ID | Product | Item records | Net recorded profit |
|---|---|---:|---:|
| 208 | SOLE E35 Elliptical | 15 | -965.12 |
| 860 | Bushnell Pro X7 Jolt Slope Rangefinder | 11 | -255.95 |
| 60 | SOLE E25 Elliptical | 10 | -169.56 |

Three of the 118 product groups have negative aggregate recorded profit.

These three products collectively represent 36 item records, including nine negative-profit item records, and approximately -1,390.63 in net recorded profit.

No category or department exhibits negative aggregate recorded profit.

**Interpretation**

Negative aggregate recorded profitability is concentrated in a small number of product groups with limited observed transaction populations.

The results also demonstrate that positive category-level and department-level profitability can conceal negative-performing individual products.

**Business relevance**

Product-level analysis provides additional visibility beyond aggregated category and department performance.

However, these products should be evaluated in the context of their relatively small populations and limited contribution to overall negative profit.

**Limitations**

The small observed populations limit the descriptive evidence available for these products.

Historical negative aggregate recorded profit does not establish persistent unprofitability, future performance, or the suitability of product discontinuation.

**Recommended action**

Review pricing, recorded discounts, cost information, and transaction-level business context for the three products.

Collect additional evidence before recommending product removal, repricing, or changes to the product portfolio.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.6B and 6.6D
- `reports/eda/figures/15_product_commercial_performance.png`
- `reports/eda/figures/19_negative_profit_concentration.png`

### COM-05 — Department-Level Loss Concentration

**Priority:** High

**Business question**

Which department contributes the largest absolute negative-profit burden?

**Supporting evidence**

| Measure | Fan Shop department |
|---|---:|
| Department ID | 7 |
| Recorded sales | Approximately 17,113,870.94 |
| Share of overall recorded sales | 46.5244% |
| Net recorded profit | Approximately 1,834,155.44 |
| Share of overall net recorded profit | 46.2365% |
| Absolute negative profit | Approximately 1,810,937.84 |
| Share of overall absolute negative profit | 46.6310% |
| Negative-profit item rate | 18.7060% |

The Technology department has the highest observed average negative-profit magnitude per negative-profit item, approximately 430.7007 source amount units.

**Interpretation**

Fan Shop contributes the largest absolute negative-profit burden while also contributing substantial recorded sales and positive aggregate recorded profitability.

Its negative-profit contribution is close to its overall sales contribution.

The Technology department demonstrates that average loss magnitude and aggregate loss volume can identify different commercial investigation priorities.

**Business relevance**

Departments should be evaluated using both transaction scale and profitability measures.

Large absolute negative-profit contributions do not necessarily indicate disproportionately poor performance when the department also represents a large share of commercial activity.

**Limitations**

Department-level results are influenced by product composition, transaction value, and population size.

The analysis does not establish the causes of negative-profit observations or quantify achievable loss reductions.

**Recommended action**

Investigate high-contribution negative-profit products within Fan Shop.

Review Technology transactions with high negative-profit magnitudes and compare their characteristics with comparable product populations.

Use absolute losses, loss frequency, sales contribution, and net profitability together when prioritizing investigations.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.6B and 6.6D
- `reports/eda/figures/17_department_commercial_performance.png`
- `reports/eda/figures/19_negative_profit_concentration.png`

### COM-06 — Discount and Profitability Patterns

**Priority:** Medium

**Business question**

How does recorded profitability vary across reported discount bands?

**Supporting evidence**

| Reported discount band | Item records | Negative-profit rate | Recorded profit-to-net ratio | Average profit per item |
|---|---:|---:|---:|---:|
| Zero discount | 10,028 | 18.3785% | 13.0932% | 26.6666 |
| Above 0% to 5% | 50,143 | 18.6826% | 11.8242% | 23.3668 |
| Above 5% to 10% | 40,116 | 18.3667% | 12.3041% | 23.0958 |
| Above 10% to 15% | 30,087 | 18.9451% | 11.7674% | 20.7844 |
| Above 15% to 20% | 40,116 | 19.0747% | 11.6585% | 19.5448 |
| Above 20% to 25% | 10,029 | 18.4764% | 12.5157% | 19.1342 |

The analysis uses normalized reported discount rates with right-inclusive nonzero discount-band boundaries.

**Interpretation**

Average recorded profit per item decreases across the ordered discount bands.

However, negative-profit rates and recorded profit-to-net ratios do not follow a consistently increasing or decreasing pattern.

The highest discount band exhibits a higher recorded profit-to-net ratio than the preceding two bands.

**Business relevance**

Discount performance should be evaluated using multiple commercial measures rather than a single profitability ratio.

Different transaction values and product compositions may influence the observed relationships.

**Limitations**

The analysis is descriptive and does not establish the causal effect of discounts.

Product mix, transaction size, quantity, and other commercial factors have not been controlled.

Reported discount rates and effective discount-to-sales ratios are not interchangeable.

**Recommended action**

Review discount-band performance within comparable product populations.

Monitor average profit per item, recorded profit-to-net ratios, negative-profit frequency, and transaction volume together.

Avoid recommending discount policy changes solely from aggregate descriptive comparisons.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.6E
- `reports/eda/figures/20_discount_band_profitability.png`
- `docs/data_dictionary/business_kpi_dictionary.md`

### COM-07 — Geographic Commercial Performance

**Priority:** High

**Business question**

Which markets and regions contribute substantial recorded commercial activity and profitability?

**Supporting evidence**

| Market | Recorded sales share | Net recorded profit share | Recorded profit-to-net ratio |
|---|---:|---:|---:|
| Europe | 29.5568% | 29.4800% | 11.9707% |
| LATAM | 27.9399% | 28.3173% | 12.1627% |
| Pacific Asia | 22.4923% | 21.6227% | 11.5378% |
| USCA | 13.7735% | 14.2256% | 12.3930% |
| Africa | 6.2375% | 6.3544% | 12.2265% |

Europe and LATAM collectively contribute approximately 57.4967% of recorded sales.

Western Europe contributes the largest observed regional recorded sales and net recorded profit.

| Western Europe measure | Observed result |
|---|---:|
| Parent orders | 10,010 |
| Order-item records | 27,109 |
| Recorded sales | 5,894,380.7651 |
| Net recorded profit | 625,446.0805 |
| Absolute negative profit | 629,910.2689 |
| Share of overall recorded sales | 16.0240% |
| Share of overall absolute negative profit | 16.2200% |

Western Europe also contributes substantial late-order and positive delay-day volumes, as documented in LOG-05.

**Interpretation**

Recorded commercial activity is concentrated in Europe and LATAM.

Western Europe represents an important area for combined commercial and logistics monitoring because of its substantial recorded commercial activity and observed fulfillment burden.

**Business relevance**

Geographic commercial analysis supports the prioritization of regional monitoring and helps identify areas requiring coordinated commercial and operational investigation.

**Limitations**

Regional sales and profitability differences may reflect transaction volume, product composition, customer segments, and historical coverage.

The combined regional findings do not establish that fulfillment delays caused commercial losses.

Commercial and logistics measures retain their separate analytical grains.

**Recommended action**

Monitor Western Europe commercial and fulfillment measures together using conformed geographic dimensions.

Compare sales contribution, negative-profit magnitude, late fulfillment rates, and delay severity before selecting regional improvement initiatives.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.5 and 6.6F
- `reports/eda/figures/11_regional_fulfillment_performance.png`
- `reports/eda/figures/21_market_commercial_performance.png`
- `reports/eda/figures/22_regional_commercial_performance.png`

### COM-08 — Customer Segment Commercial Performance

**Priority:** Medium

**Business question**

How does recorded commercial performance vary across customer segments?

**Supporting evidence**

| Customer segment | Parent orders | Recorded sales share | Net recorded profit share | Recorded profit-to-net ratio | Negative-profit rate |
|---|---:|---:|---:|---:|---:|
| Consumer | 34,119 | 51.9123% | 52.2697% | 12.0802% | 18.6046% |
| Corporate | 19,856 | 30.3615% | 30.3152% | 11.9890% | 18.8249% |
| Home Office | 11,777 | 17.7262% | 17.4151% | 11.7901% | 18.8481% |

The observed difference between the highest and lowest segment profit-to-net ratios is 0.2901 percentage points.

The observed difference between the highest and lowest segment negative-profit rates is 0.2435 percentage points.

**Interpretation**

Consumer is the largest observed customer segment by recorded commercial activity and net recorded profit.

Although the segments differ substantially in transaction volume and financial contribution, their aggregate recorded profitability ratios and negative-profit rates are relatively similar.

**Business relevance**

Customer segment contribution should be monitored separately from profitability efficiency.

A larger aggregate recorded profit contribution may primarily reflect a larger commercial population rather than substantially different profitability characteristics.

**Limitations**

Segment-level results do not establish customer lifetime value, customer retention, purchasing motivation, or individual customer profitability.

The analysis does not control for product, market, or reporting-period composition.

**Recommended action**

Maintain segment-level commercial monitoring while investigating product and market composition within each segment.

Avoid assigning customer-level value or recommending segment-specific pricing strategies solely from these aggregate observations.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.6F
- `reports/eda/figures/23_customer_segment_commercial_performance.png`

## 6. Temporal and Order Composition Insights

### TMP-01 — Reporting Coverage and Comparable Periods

**Priority:** High

**Business question**

Which historical reporting periods can be compared without mixing full-calendar-year and partial-year populations?

**Supporting evidence**

| Coverage measure | Observed result |
|---|---|
| Earliest order date | 2015-01-01 |
| Latest order date | 2018-01-31 |
| Earliest shipping date | 2015-01-03 |
| Latest shipping date | 2018-02-06 |
| Observed order months | 37 |
| Observed shipping months | 38 |
| Missing intermediate order months | 0 |
| Missing intermediate shipping months | 0 |

| Order year | Total orders | Reporting coverage |
|---|---:|---|
| 2015 | 20,904 | Full calendar year |
| 2016 | 20,859 | Full calendar year |
| 2017 | 21,866 | Full calendar year |
| 2018 | 2,123 | January only |

Full-calendar-year comparisons are restricted to 2015–2017. January-to-January comparisons include 2015–2018.

**Interpretation**

The analytical population spans 37 consecutive order months. However, the 2018 order population contains only January observations and is not directly comparable with the preceding full calendar years.

Shipping-date coverage extends into February 2018, reflecting shipments associated with previously recorded orders.

**Business relevance**

Comparable reporting windows are necessary for meaningful historical performance comparisons. Mixing partial-year and full-year totals could produce misleading conclusions about commercial and operational changes.

**Limitations**

The absence of missing intermediate calendar months does not establish complete source capture.

Order-date and shipping-date populations represent different reporting perspectives and should not be treated as interchangeable.

**Recommended action**

Use full-calendar-year comparisons for 2015–2017 and comparable January periods when including 2018.

Clearly identify partial periods in dashboard filters, titles, and reporting annotations.

Maintain separate order-date and shipping-date reporting semantics.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.7A and 6.7F
- `reports/eda/kpi_reconciliation.csv`
- `docs/architecture/eda_runbook.md`

### TMP-02 — Monthly Commercial Performance

**Priority:** High

**Business question**

How did recorded commercial performance vary across the observed order months?

**Supporting evidence**

| Order month | Total orders | Approximate recorded sales | Approximate net recorded profit |
|---|---:|---:|---:|
| September 2017 | 1,723 | 1,143,775 | 122,462 |
| October 2017 | 2,101 | 1,073,994 | 113,447 |
| November 2017 | 2,055 | 626,914 | 67,791 |
| December 2017 | 2,124 | 503,911 | 65,838 |
| January 2018 | 2,123 | 331,650 | 33,842 |

Financial amounts are displayed at rounded precision in source amount units.

September 2017 exhibits the highest monthly recorded sales in the observed population. January 2018 exhibits the lowest monthly recorded sales and net recorded profit.

August 2017 exhibits the highest monthly net recorded profit, approximately 131,501.16 source amount units.

**Interpretation**

Recorded sales and net recorded profit declined substantially during the final observed order months.

The highest monthly sales and highest monthly profit occurred in different reporting periods, demonstrating that sales performance and profitability should be monitored separately.

**Business relevance**

Monthly commercial monitoring can identify changes that are concealed by overall or annual totals.

The late-2017 commercial transition warrants focused investigation of order composition, recorded quantities, product mix, and source reporting practices.

**Limitations**

The observed decline does not establish a decline in market demand, customer retention, or operational capacity.

Historical source coverage, transaction composition, and recording practices may influence the observed results.

The available data do not establish the cause of the commercial transition.

**Recommended action**

Monitor monthly recorded sales, net amounts, profit, order volume, and average commercial amounts per order.

Investigate the September 2017–January 2018 transition using product and order composition evidence before recommending commercial interventions.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.7B
- `reports/eda/figures/24_monthly_commercial_performance.png`

### TMP-03 — Monthly and Annual Growth Comparisons

**Priority:** Medium

**Business question**

Which observed periods exhibit the largest increases and decreases in recorded sales relative to comparable earlier periods?

**Supporting evidence**

| Recorded sales growth measure | Observed result |
|---|---|
| Largest month-over-month increase | March 2015: 13.4026% |
| Largest month-over-month decrease | November 2017: -41.6278% |
| Largest year-over-year increase | September 2017: 14.1040% |
| Largest year-over-year decrease | January 2018: -67.7915% |
| Valid month-over-month comparisons | 36 |
| Valid year-over-year comparisons | 25 |

Month-over-month comparisons use the preceding calendar month. Year-over-year comparisons use the same calendar month in the preceding year.

Growth rates are calculated only when the required prior-period observation exists and its denominator is positive.

**Interpretation**

The largest observed monthly and annual recorded sales decreases occur near the end of the historical order-date coverage.

The year-over-year January 2018 decline provides a same-calendar-month comparison rather than an invalid comparison between a partial year and a full year.

**Business relevance**

Growth measures provide additional context for identifying changes in historical commercial performance.

Comparing both month-over-month and year-over-year results helps distinguish immediate changes from comparisons against the same calendar period in the previous year.

**Limitations**

The growth analysis does not establish recurring seasonality, long-term trends, or future commercial performance.

The limited historical observation window and possible structural changes restrict interpretation.

Undefined growth comparisons are retained as missing values rather than replaced with zero.

**Recommended action**

Monitor month-over-month and year-over-year recorded commercial changes with explicit comparison periods.

Review underlying transaction composition when large changes occur.

Do not extrapolate the observed growth rates into forecasts.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.7B and 6.7F
- `reports/eda/figures/25_monthly_commercial_growth.png`

### TMP-04 — Order Composition and Basket-Size Transition

**Priority:** High

**Business question**

Did changes in order composition accompany the observed decline in recorded commercial amounts?

**Supporting evidence**

| Order month | Orders | Order-item records | Recorded units |
|---|---:|---:|---:|
| August 2017 | 1,768 | 5,305 | 11,095 |
| September 2017 | 1,723 | 5,189 | 10,502 |
| October 2017 | 2,101 | 2,255 | 2,490 |
| November 2017 | 2,055 | 2,055 | 2,055 |
| December 2017 | 2,124 | 2,124 | 2,124 |
| January 2018 | 2,123 | 2,123 | 2,123 |

From September 2017 to October 2017:

- Order count increased by approximately 21.94%.
- Order-item records decreased by approximately 56.54%.
- Recorded units decreased by approximately 76.29%.

Across November 2017–January 2018, the observed population contains 6,302 orders, 6,302 order-item records, and 6,302 recorded units.

Each order in these three months contains one item record and one recorded unit.

**Interpretation**

The final observed months exhibit a substantial change in recorded order composition.

Order counts remained relatively high while the number of item records and recorded units per order declined.

The one-item, one-unit order structure observed during November 2017–January 2018 differs substantially from the earlier multi-item and multi-unit order patterns.

**Business relevance**

Order volume alone is insufficient for understanding commercial performance.

Basket size, recorded units per order, and item records per order provide important additional measures for interpreting commercial changes.

**Limitations**

The observed composition transition does not establish whether customer purchasing behaviour changed.

Source extraction, reporting practices, order recording rules, product availability, and other unobserved factors may influence the pattern.

The underlying cause of the transition remains undetermined.

**Recommended action**

Monitor item records per order, recorded units per order, single-item order rates, and single-unit order rates.

Investigate source-system recording practices and order composition before attributing the transition to changing customer demand.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.7D and 6.7E
- `reports/eda/figures/27_monthly_order_composition.png`

### TMP-05 — Recorded Sales Change and Product Composition

**Priority:** High

**Business question**

Why should recorded sales changes be interpreted using order volume, basket composition, and recorded value measures together?

**Supporting evidence**

| Measure | September 2017 | January 2018 |
|---|---:|---:|
| Orders | 1,723 | 2,123 |
| Order-item records | 5,189 | 2,123 |
| Recorded units | 10,502 | 2,123 |
| Approximate recorded sales | 1,143,775 | 331,650 |
| Average recorded sales per order | 663.8277 | 156.2177 |

Between September 2017 and January 2018:

- Recorded sales decreased by approximately 71.00%.
- Order count increased by approximately 23.22%.

The recorded sales decomposition uses the following multiplicative identity:

Recorded sales = Orders × Items per order × Units per item × Recorded sales per unit.

Phase 6.7E examines the observed sales transition using this identity and supporting product-composition analysis.

**Interpretation**

Increasing order counts did not prevent the substantial decline in recorded sales.

The reduction in recorded sales per order demonstrates that the observed commercial transition cannot be understood from order volume alone.

Basket composition and recorded value measures provide additional descriptive explanations of how commercial totals changed.

**Business relevance**

Commercial monitoring should distinguish order frequency from transaction composition and recorded transaction value.

A decomposition framework supports investigation of changes in total recorded sales without requiring a predictive or causal model.

**Limitations**

The decomposition is an arithmetic identity rather than a causal model.

Individual decomposition components should not be interpreted as independently estimated commercial effects.

Product-composition differences do not establish changes in customer preferences, pricing strategy, or inventory availability.

The available source does not establish the underlying reason for the structural transition.

**Recommended action**

Monitor recorded sales alongside order counts, items per order, units per item, and recorded sales per unit.

Review monthly product contributions and compare the composition of the pre-transition and post-transition populations.

Obtain additional source-system and operational evidence before attributing the observed changes to a specific cause.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.7B, 6.7D, and 6.7E
- `reports/eda/figures/28_recorded_sales_change_decomposition.png`
- `reports/eda/figures/29_product_mix_transition.png`

### TMP-06 — Monthly Fulfillment Performance Monitoring

**Priority:** Medium

**Business question**

How should monthly fulfillment performance be monitored while preserving the validated operational KPI definitions?

**Supporting evidence**

| Overall operational reference | Observed result |
|---|---:|
| Total orders | 65,752 |
| Eligible orders | 62,897 |
| Late orders | 36,048 |
| Overall late fulfillment rate | 57.3127% |
| Overall cancellation rate | 4.3421% |
| Total positive delay days | 58,330 |
| Severe late orders | 4,908 |
| Severe positive delay days | 17,180 |

The monthly analysis covers 37 order months.

Monthly logistics KPI reconciliation includes 703 comparisons across 37 months and 19 logistics measures.

Monthly commercial KPI reconciliation includes 222 comparisons across 37 months and six commercial measures.

All 925 monthly SQL–Python KPI comparisons passed.

**Interpretation**

Monthly fulfillment analysis provides a reporting-period perspective on late fulfillment, cancellation patterns, and delay severity.

The overall late fulfillment rate must be calculated from total late orders divided by total eligible orders, rather than as an unweighted average of monthly rates.

Monthly commercial and logistics indicators provide complementary views of historical business performance.

**Business relevance**

Monitoring operational rates together with monthly volumes and delay magnitudes supports more informative comparisons across reporting periods.

Consistent monthly KPI definitions also improve the reliability of downstream dashboard reporting.

**Limitations**

Monthly fulfillment comparisons may be affected by shipping-mode composition, destination mix, and source reporting coverage.

Commercial changes and fulfillment changes observed during the same month do not establish a causal relationship.

The historical analysis does not establish future fulfillment performance.

**Recommended action**

Maintain monthly monitoring of late fulfillment rates, cancellation rates, positive delay days, severe delays, and eligible-order counts.

Provide shipping-mode and geographic filters while preserving order-level denominators.

Use weighted operational rates for combined reporting periods and retain separate order-date and shipping-date perspectives.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.7A and 6.7C
- `reports/eda/figures/26_monthly_logistics_performance.png`
- `reports/eda/kpi_reconciliation.csv`
- `docs/data_dictionary/business_kpi_dictionary.md`

## 7. Outlier and Unusual-Value Insights

### OUT-01 — Commercial Unusual-Value Population

**Priority:** Medium

**Business question**

How frequently do commercial observations exhibit unusual numerical values relative to the historical analytical population?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Total commercial item records | 180,519 |
| Numerical features screened | 8 |
| Total feature-level IQR flags | 48,258 |
| Unique flagged item records | 30,034 |
| Records without flags | 150,485 |
| Records with multiple flags | 15,654 |
| Overall flagged record rate | 16.6376% |

| Numerical feature | Flagged records | Flag rate |
|---|---:|---:|
| Recorded item profit | 18,942 | 10.4931% |
| Reported profit ratio | 17,300 | 9.5835% |
| Recorded discount amount | 7,537 | 4.1752% |
| Recorded unit price | 2,048 | 1.1345% |
| Recorded net amount | 1,943 | 1.0763% |
| Recorded line sales | 488 | 0.2703% |
| Quantity | 0 | 0.0000% |
| Reported discount rate | 0 | 0.0000% |

The analysis uses feature-specific fences based on the 1.5 × IQR screening rule.

**Interpretation**

Approximately one-sixth of commercial item records contain at least one numerical value outside its corresponding IQR fences.

Recorded item profit and reported profit ratio exhibit the highest feature-level flag frequencies.

Some observations are flagged across multiple features, explaining why the total number of feature-level flags exceeds the number of unique flagged records.

**Business relevance**

Numerical screening provides a structured approach to identifying unusual commercial observations requiring additional investigation.

Feature-level and record-level flag counts provide complementary information about the distribution of unusual values.

**Limitations**

IQR flags do not establish that an observation is incorrect, fraudulent, or operationally undesirable.

Global feature distributions do not account for product-specific characteristics.

Related numerical features can flag the same observation.

**Recommended action**

Use unusual-value flags as descriptive investigation indicators rather than automatic exclusion rules.

Review flagged observations in the context of their products, transaction characteristics, and recorded financial contributions.

Preserve the complete validated analytical population.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.8A and 6.8B
- `reports/eda/figures/30_commercial_iqr_outliers.png`

### OUT-02 — Lower-Profit-Tail Loss Concentration

**Priority:** High

**Business question**

How much of the observed negative-profit burden is concentrated within the lower tail of recorded item profit?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Total commercial item records | 180,519 |
| Negative-profit item records | 33,784 |
| Lower-profit-tail records | 13,727 |
| Lower-tail share of all item records | 7.6042% |
| Lower-tail share of negative-profit records | 40.6317% |
| Overall absolute negative profit | 3,883,547.3458 |
| Lower-tail absolute negative profit | 3,284,098.0359 |
| Lower-tail share of absolute negative profit | 84.5644% |
| Average recorded profit per lower-tail item | -239.2437 |

| Measure | IQR flagged | Not IQR flagged |
|---|---:|---:|
| Item population share | 16.6376% | 83.3624% |
| Recorded sales share | 25.2135% | 74.7865% |
| Absolute negative-profit share | 90.7798% | 9.2202% |
| Negative-profit item rate | 62.1396% | 10.0482% |

Financial amounts are expressed in source amount units.

**Interpretation**

A relatively small proportion of commercial item records contributes a substantial share of observed absolute negative profit.

The lower profit tail represents approximately 7.6% of all item records but accounts for approximately 84.6% of absolute negative profit.

**Business relevance**

Loss-magnitude analysis provides additional investigation priorities beyond negative-profit frequency alone.

Reviewing large negative-profit observations may help the business understand the composition of its recorded profitability burden.

**Limitations**

Recorded item profit and reported profit ratio contribute directly to the outlier selection rule. Therefore, the observed concentration of negative profit within flagged observations is partly related to the classification methodology.

The findings do not establish independent predictive risk.

The observed absolute negative-profit amount is not an estimate of recoverable profit or achievable cost savings.

**Recommended action**

Prioritize investigation of large recorded negative-profit observations.

Review available pricing, discount, cost, and transaction context before determining whether the recorded negative-profit burden is avoidable.

Monitor loss magnitude alongside loss frequency and net recorded profit.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.6D and 6.8C
- `reports/eda/figures/19_negative_profit_concentration.png`
- `reports/eda/figures/31_commercial_outlier_business_impact.png`

### OUT-03 — Dimensional Outlier Concentration

**Priority:** High

**Business question**

Which commercial portfolio groups contribute substantial lower-tail negative-profit amounts?

**Supporting evidence**

| Dimension | Total groups | Selected groups ranked by lower-tail loss | Recorded sales share | Lower-tail loss share |
|---|---:|---:|---:|---:|
| Product | 118 | 10 | 89.9757% | 90.7491% |
| Category | 51 | 10 | 90.2271% | 90.9891% |
| Department | 11 | 5 | 94.4556% | 95.2116% |

| Selected group | Recorded sales share | Lower-tail loss share |
|---|---:|---:|
| Product 1004 | 18.8384% | 20.6739% |
| Fan Shop department | 46.5244% | 48.6155% |

Dell Laptop, product 1351, contains 442 item records. All 442 records are flagged by at least one numerical IQR rule, while the product exhibits positive aggregate recorded profit of approximately 69,656.81 source amount units.

All 180 product, category, and department group instances were reconciled to the overall commercial population and lower-tail negative-profit amount.

**Interpretation**

Lower-tail negative-profit amounts are concentrated within a relatively small number of commercial portfolio groups.

However, these groups also account for substantial recorded sales contributions.

A high unusual-value rate does not necessarily indicate negative aggregate profitability, as demonstrated by the Dell Laptop population.

**Business relevance**

Dimensional concentration helps identify specific commercial groups for investigation.

Comparing financial contribution with unusual-value frequency provides a more informative assessment than ranking groups solely by outlier rates.

**Limitations**

Global IQR boundaries may classify legitimate high-priced products as unusual.

Product characteristics and transaction volume influence dimensional flag rates and financial contributions.

Product, category, and department groups represent overlapping aggregation perspectives and should not be added together.

The analysis does not establish the underlying causes of recorded negative profit.

**Recommended action**

Compare lower-tail loss contributions with recorded sales shares, item populations, and net recorded profitability.

Investigate high-contribution commercial groups while preserving legitimate product-specific numerical characteristics.

Avoid automatically excluding or discontinuing products solely because of high unusual-value rates.

**Evidence references**

- `notebooks/eda.ipynb` — Phase 6.8C
- `reports/eda/figures/31_commercial_outlier_business_impact.png`

### OUT-04 — Statistical Outliers Versus Operational Failures

**Priority:** High

**Business question**

Can statistical unusual-value screening replace business-defined fulfillment performance monitoring?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Eligible logistics orders | 62,897 |
| IQR-flagged eligible orders | 12,518 |
| Overall logistics IQR flag rate | 19.9024% |
| Early-tail outliers | 7,610 |
| Late-tail outliers | 4,908 |
| Late orders within IQR fences | 31,140 |
| Severe share of all late orders | 13.6152% |
| Severe share of positive delay days | 29.4531% |

| Shipping mode | Late fulfillment rate | IQR flag rate |
|---|---:|---:|
| First Class | 100.0000% | 0.0000% |
| Second Class | 79.9853% | 40.0457% |
| Same Day | 48.3710% | 0.0000% |
| Standard Class | 39.8464% | 20.2222% |

All Second Class IQR flags represent severe late fulfillment.

All Standard Class IQR flags represent orders fulfilled two calendar days earlier than their scheduled duration.

**Interpretation**

Statistical unusual-value screening and business-defined fulfillment classifications measure different concepts.

First Class exhibits a 100% late fulfillment rate despite having no IQR flags.

Conversely, Standard Class contains early-tail outliers that do not represent late fulfillment failures.

**Business relevance**

Statistical screening alone would fail to identify the systematic First Class late fulfillment pattern.

Operational performance monitoring must therefore retain business-defined expectations and eligible-order denominators.

**Limitations**

Global IQR fences are determined by the observed numerical distribution rather than contractual or operational service requirements.

The observed equivalence between upper-tail IQR flags and severe late fulfillment is specific to this historical population.

Early fulfillment may have other operational implications that are not captured by the available data.

**Recommended action**

Retain late fulfillment rate, late-order count, positive delay days, and severe late-order measures as primary operational monitoring indicators.

Use statistical unusual-value screening as a complementary analytical technique.

Investigate First Class reliability and Second Class delay severity separately.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.5 and 6.8D
- `reports/eda/figures/09_shipping_mode_delay_severity.png`
- `reports/eda/figures/32_logistics_iqr_and_delay_severity.png`

## 8. Descriptive Correlation Insights

The correlation analysis uses Pearson coefficients to describe linear associations and Spearman coefficients to describe rank-based monotonic associations.

Commercial correlations use 180,519 order-item records. Logistics correlations use 62,897 eligible orders.

The analysis includes four validated correlation matrices, 31 unique feature pairs, and 62 independently reconciled unique-pair coefficients.

All previously flagged observations remain included in their respective analytical populations.

The correlation insight identifiers below belong to this business insight register and are independent of the detailed interpretation identifiers used in Phase 6.8F.

### COR-01 — Mathematical Dependencies and Related Measures

**Priority:** Medium

**Business question**

Which strong numerical relationships require caution because the corresponding measures share calculation structures?

**Supporting evidence**

| Commercial relationship | Pearson | Spearman |
|---|---:|---:|
| Recorded line sales and recorded net amount | 0.9897 | 0.9863 |
| Recorded item profit and reported profit ratio | 0.8237 | 0.8080 |
| Recorded unit price and recorded line sales | 0.7899 | 0.6667 |
| Recorded discount amount and reported discount rate | 0.6600 | 0.7953 |

| Logistics relationship | Pearson | Spearman |
|---|---:|---:|
| Actual and scheduled shipping days | 0.5138 | 0.4967 |
| Actual shipping days and duration difference | 0.6145 | 0.6060 |
| Scheduled shipping days and duration difference | -0.3611 | -0.3540 |

The shipping duration difference is calculated as actual shipping days minus scheduled shipping days.

**Interpretation**

Several strong commercial correlations occur between related recorded financial measures.

The logistics duration difference is mathematically dependent on actual and scheduled shipping durations.

These associations should not automatically be interpreted as independent commercial or operational drivers.

**Business relevance**

Understanding calculation dependencies helps prevent misleading interpretations of strong correlations.

It also supports consistent KPI definitions and appropriate dashboard measure selection.

**Limitations**

Strong numerical association does not establish exact calculation equivalence.

Recorded commercial amounts and reported source rates contain previously documented calculation differences.

Correlation does not establish causal relationships.

**Recommended action**

Retain separately defined recorded commercial measures and their validated ratio calculations.

Use business-defined fulfillment measures rather than interpreting duration correlations as evidence of independent operational causes.

Document mathematical relationships and shared calculation structures in analytical reports.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.8E and 6.8F
- `reports/eda/figures/33_commercial_pearson_spearman_correlations.png`
- `reports/eda/figures/34_logistics_pearson_spearman_correlations.png`
- `docs/data_dictionary/business_kpi_dictionary.md`

### COR-02 — Sales and Profitability Associations

**Priority:** High

**Business question**

Do larger recorded commercial amounts consistently correspond to larger recorded profits?

**Supporting evidence**

| Relationship | Pearson | Spearman | Absolute method difference |
|---|---:|---:|---:|
| Recorded net amount and recorded item profit | 0.1335 | 0.4413 | 0.3078 |
| Recorded line sales and recorded item profit | 0.1318 | 0.4363 | 0.3045 |
| Recorded unit price and recorded item profit | 0.1035 | 0.2872 | 0.1837 |

These three relationships exhibit the largest absolute differences between Pearson and Spearman coefficients among the 28 commercial feature pairs.

**Interpretation**

The observed relationships between commercial amounts and recorded profit exhibit larger rank-based associations than linear associations.

Higher recorded sales or net amounts do not consistently correspond to proportionally higher recorded profits.

**Business relevance**

Commercial monitoring should distinguish transaction value from recorded profitability.

Sales-focused reporting alone may conceal differences in profit contribution and negative-profit magnitude.

**Limitations**

Extreme observations, nonlinear relationships, repeated values, and product composition may influence the differences between correlation methods.

The analysis does not establish which factors caused the observed coefficient differences.

The coefficients do not quantify causal effects or predictive accuracy.

**Recommended action**

Monitor recorded sales, net amounts, recorded profit, profitability ratios, and negative-profit contributions together.

Compare commercial performance within relevant product and transaction populations.

Review the characteristics of large negative-profit observations rather than assuming higher sales automatically improve profitability.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.8E and 6.8F
- `reports/eda/figures/33_commercial_pearson_spearman_correlations.png`
- `reports/eda/figures/31_commercial_outlier_business_impact.png`

### COR-03 — Discount and Profitability Associations

**Priority:** Medium

**Business question**

What aggregate numerical associations exist between reported discount rates and recorded profitability?

**Supporting evidence**

| Relationship | Pearson | Spearman |
|---|---:|---:|
| Reported discount rate and recorded item profit | -0.0186 | -0.0537 |
| Reported discount rate and reported profit ratio | -0.0027 | -0.0018 |

The discount-band analysis documented in COM-06 also identifies a decline in average recorded profit per item from 26.6666 in the zero-discount population to 19.1342 in the highest discount band.

However, negative-profit rates and recorded profit-to-net ratios do not exhibit consistently monotonic patterns across discount bands.

**Interpretation**

The aggregate linear and monotonic associations between reported discount rate and the selected profitability measures are close to zero.

The correlation and discount-band results provide different descriptive perspectives on commercial performance.

Neither result independently establishes the causal effect of discounts.

**Business relevance**

Discount performance cannot be evaluated reliably using an aggregate correlation coefficient alone.

Comparative commercial measures and transaction composition provide additional business context.

**Limitations**

Near-zero correlations do not establish statistical independence or the absence of a discount effect.

Product mix, transaction value, recorded quantity, and other commercial characteristics may influence the observed relationships.

The analysis does not estimate optimal discount levels.

**Recommended action**

Review discount and profitability patterns within comparable product populations.

Monitor recorded discount amounts, reported discount rates, average profit per item, negative-profit frequency, and recorded profitability ratios together.

Obtain additional business evidence before recommending discount policy changes.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.6E, 6.8E, and 6.8F
- `reports/eda/figures/20_discount_band_profitability.png`
- `reports/eda/figures/33_commercial_pearson_spearman_correlations.png`

### COR-04 — Quantity and Unit Price Association

**Priority:** Medium

**Business question**

How are recorded item quantities associated with recorded unit prices?

**Supporting evidence**

| Measure | Observed result |
|---|---:|
| Commercial observations | 180,519 |
| Pearson correlation | -0.4762 |
| Spearman correlation | -0.6151 |
| Absolute method difference | 0.1388 |
| Single-unit item records | 99,134 |
| Single-unit share of item records | 54.9161% |

Both correlation methods identify a negative observed association between recorded item quantity and recorded unit price.

**Interpretation**

Higher recorded unit prices tend to occur with lower recorded item quantities within the historical analytical population.

The rank-based negative association is larger in magnitude than the linear association.

**Business relevance**

Quantity and recorded price composition are important considerations when interpreting changes in recorded sales and order value.

The finding complements the observed order composition transition documented in TMP-04 and TMP-05.

**Limitations**

The aggregate relationship may reflect differences in product characteristics, price distributions, and reporting-period composition.

The analysis does not estimate price elasticity, consumer demand, or the causal effect of changing prices.

**Recommended action**

Review recorded quantity distributions within comparable product groups and reporting periods.

Monitor recorded unit prices, quantities, and sales contributions together.

Do not infer pricing strategy effectiveness from the aggregate correlation coefficients.

**Evidence references**

- `notebooks/eda.ipynb` — Phases 6.4, 6.7D, 6.8E, and 6.8F
- `reports/eda/figures/04_item_quantity_distribution.png`
- `reports/eda/figures/27_monthly_order_composition.png`
- `reports/eda/figures/33_commercial_pearson_spearman_correlations.png`
