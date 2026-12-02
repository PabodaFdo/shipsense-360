# ShipSense 360 — Business SQL Analysis

**Project scope:** V3.0, Phase 5, Step 5.5  
**Snapshot:** ETL batch 173; PostgreSQL 18.4; `shipsense360`  
**Evidence:** Developer-supplied PostgreSQL execution outputs reviewed on 2026-12-02.  
**Status:** Both query scripts reached completion and rollback; result review passed. Step 5.5A exit code 0 was supplied; Step 5.5B exit code was not included in the supplied result file. Git checkpoint pending at report preparation.

## 1. Executive summary

The observed historical data contains 65,752 orders, 180,519 item records and 384,079 recorded units. Among 62,897 eligible non-cancelled orders, 36,048 were classified as late (57.3127%). The cancellation rate across all orders was 4.3421%. Recorded line sales total 36,784,735.01 and recorded item profit totals 3,966,902.97 at display precision.

- First Class has the highest observed late rate (100.0000%), but Standard Class contributes the largest late-order volume (14,995; 41.5973% of all late orders).
- Europe leads market-level recorded sales and late-order volume. Western Europe leads regional late-order volume, whereas Central Africa has the highest observed regional late rate and a smaller denominator.
- Fishing leads category sales and recorded profit. The top five categories account for approximately 60.68% of recorded sales; three of 118 products have negative aggregate recorded profit.
- Recorded order composition changes sharply in October 2017. Every observed order in November 2017 through January 2018 contains one item record and one recorded unit. The cause is unverified; temporal comparisons must retain this caveat.

## 2. Data and analytical contracts

The portfolio consumes the previously validated standard views in `mart` (eight logistics views and ten commercial views). Logistics measurements are at order grain; commercial measurements are at item grain. Shared-domain reports join independently aggregated summaries at matching keys, not raw facts. The default reporting date is order date. Logistics rates and durations follow the eligible-order contract; cancellation uses all orders as its denominator. Commercial measures include all recorded items, including cancelled items and negative recorded profit. Amounts are stored source values: currency, recognized revenue and realized accounting profit are not verified. See `docs/data_dictionary/business_kpi_dictionary.md`, the mart architecture documents, and mart validation reports.

All SQL is read-only in repeatable-read transactions and ends in `ROLLBACK`. Ratios use `NULLIF`; ranks use unrounded components, and presentation rounding is applied after calculation. Missing comparisons are NULL, not zero. The 37 observed order months span January 2015 to January 2018, with no unknown month. Observed dates do not prove source completeness. 2018 is a partial reporting year; no full-year comparison is made for it.

## 3. Query catalogue and actual results

| ID | Question and reporting grain | SQL technique | Expected structure / actual rows |
|---|---|---|---|
| BQ-01 | Monthly orders and commercial performance; order month | Join independent monthly views | 37 / 37 |
| BQ-02 | Shipping-mode late-rate ranking; mode key | CTE, RANK, safe division | 4 / 4 |
| BQ-03 | Shipping-mode share of late orders; mode key | Window SUM, DENSE_RANK | 4 / 4 |
| BQ-04a | Market performance; market | Summary join | 5 / 5 |
| BQ-04b | Regional performance; market and region | CTE, RANK, percentile_disc, CASE, join | 23 / 23 |
| BQ-05 | Actual versus scheduled duration; mode | CTE, scalar subquery, CASE | 4 / 4 |
| BQ-06 | Customer segment performance; segment key | Summary join | 3 / 3 |
| BQ-07 | Category sales ranking; category ID and name | DENSE_RANK | 51 / 51 |
| BQ-08 | Negative-total products; product, plus overall summary | CTE, IN subquery, FILTER, aggregate | Variable / 3; summary 1 / 1 |
| BQ-09 | Category contribution; category ID and name | Window SUM, safe division | 51 / 51 |
| BQ-10 | Cumulative recorded line sales; order month | SUM OVER with explicit ROWS frame | 37 / 37 |
| BQ-11 | Month-over-month change; order month | LAG, calendar adjacency, CASE | 37 / 37 |
| BQ-12 | Same-month year-over-year change; order month | LEFT self-join, safe division | 37 / 37 |
| BQ-13 | Historical operational review; market, region and mode | CTE, RANK, ROW_NUMBER, CASE, descriptive quartile | 92 / 92 |
| BQ-01 follow-up | Order composition; parent order + month, then month | Two-stage aggregation, FILTER, summary joins | 37 / 37 |

Script 19 contains seven business result sets (80 rows) plus one metadata row. Script 20 contains nine result sets (346 rows, including the three negative-total products and their one-row summary). Total: 16 business result sets, 426 rows, excluding the metadata row. Earlier planning arithmetic of 344 fixed rows for script 20 was incorrect; the fixed count is 343.

## 4. Logistics and cross-domain findings (script 19)

### BQ-01 — Monthly volume and recorded sales

The independent monthly summaries join on `order_month_start` after verifying key uniqueness and identical coverage. September 2017 has the highest observed monthly recorded line sales (1,143,775.11); January 2018 has the lowest (331,650.12), approximately 71.00% below September 2017. The order count rises from 1,723 to 2,123 over those months, while item records decline from 5,189 to 2,123. This motivates the composition diagnostic in Section 6, not a causal conclusion about business demand.

### BQ-02 and BQ-03 — Shipping-mode performance

| Shipping mode | Eligible | Late | Late rate (%) | Share of all late orders (%) |
|---|---:|---:|---:|---:|
| First Class | 9,602 | 9,602 | 100.0000 | 26.6367 |
| Second Class | 12,256 | 9,803 | 79.9853 | 27.1943 |
| Same Day | 3,407 | 1,648 | 48.3710 | 4.5717 |
| Standard Class | 37,632 | 14,995 | 39.8464 | 41.5973 |

A late rate divides by eligible orders in its own mode; contribution divides by all 36,048 late orders. Use both metrics to frame an operational review. Overall rates are recomputed from counts, never averaged across modes.

### BQ-04 — Markets and regions

| Market | Orders | Late orders | Late rate (%) | Recorded line sales |
|---|---:|---:|---:|---:|
| Europe | 18,561 | 10,199 | 57.4171 | 10,872,396.80 |
| Pacific Asia | 17,577 | 9,720 | 57.6752 | 8,273,743.74 |
| LATAM | 17,181 | 9,339 | 56.8966 | 10,277,612.84 |
| USCA | 8,579 | 4,704 | 57.5202 | 5,066,528.71 |
| Africa | 3,854 | 2,086 | 56.5465 | 2,294,452.93 |

Western Europe has the largest regional late volume (5,585 / 9,563 eligible; 58.4022%). Central Africa has the highest regional late rate (320 / 533; 60.0375%). The discrete lower quartile of positive regional eligible counts is 1,013; six of 23 regions are at or below that reference. The caution is descriptive, not a statistical significance threshold, exclusion rule or approved SLA. Preserve market and region together as the group key.

### BQ-05 — Actual versus scheduled calendar days

| Mode | Avg actual | Avg scheduled | Avg signed difference |
|---|---:|---:|---:|
| Second Class | 4.002937 | 2.000000 | +2.002937 |
| First Class | 2.000000 | 1.000000 | +1.000000 |
| Same Day | 0.483710 | 0.000000 | +0.483710 |
| Standard Class | 3.994553 | 4.000000 | -0.005447 |

The overall eligible-order difference is +0.565893 calendar days. Second Class has the largest average positive deviation. The same eligible population is used for both averages; the signed difference is not an average absolute delay. Recorded shipping dates do not verify final customer receipt.

### BQ-06 — Customer segments

| Segment | Orders | Recorded line sales | Late rate (%) |
|---|---:|---:|---:|
| Consumer | 34,119 | 19,095,790.16 | 57.2515 |
| Corporate | 19,856 | 11,168,406.84 | 57.1646 |
| Home Office | 11,777 | 6,520,538.02 | 57.7401 |

Consumer contributes approximately 51.91% of recorded line sales. Segment late rates are close in this snapshot; this comparison does not establish segment-related causes.

## 5. Commercial and advanced SQL findings (script 20)

### BQ-07 and BQ-09 — Category ranking and concentration

| Rank | Category ID | Category | Recorded line sales | Sales share (%) |
|---:|---:|---|---:|---:|
| 1 | 45 | Fishing | 6,929,653.69 | 18.8384 |
| 2 | 17 | Cleats | 4,431,942.78 | 12.0483 |
| 3 | 43 | Camping & Hiking | 4,118,425.57 | 11.1960 |
| 4 | 9 | Cardio Equipment | 3,694,843.20 | 10.0445 |
| 5 | 24 | Women's Apparel | 3,147,800.00 | 8.5574 |

The top five contribute approximately 60.6846% and the top eight 84.8647% (sums of displayed shares). Fishing also has the highest recorded category profit (756,220.77). Category IDs 37 and 13 both have the Electronics label but rank 13 and 21 respectively. Keep them separate. Monitor concentration descriptively; future demand and inventory risks are not established.

### BQ-08 — Negative aggregate recorded item profit

| Product ID | Product | Items | Negative-profit items | Recorded profit |
|---:|---|---:|---:|---:|
| 208 | SOLE E35 Elliptical | 15 | 3 | -965.12 |
| 860 | Bushnell Pro X7 Jolt Slope Rangefinder | 11 | 3 | -255.95 |
| 60 | SOLE E25 Elliptical | 10 | 3 | -169.56 |
| | Total | 36 | 9 | -1,390.63 |

Three of 118 observed products (2.54%) have negative total recorded item profit. The snapshot also contains 33,784 negative-profit item records across all products, a different population. Review these small product populations and source financial consistency before considering commercial actions. Negative recorded profit is not verified accounting loss.

### BQ-10 — Running total

The cumulative amount is 12,340,831.43 at December 2015, 24,644,648.76 at December 2016, 36,453,084.90 at December 2017, and 36,784,735.01 at January 2018. The last value matches the displayed overall total. This is a running total from the first observed month, not a calendar-year YTD measure or forecast.

### BQ-11 and BQ-12 — Period comparisons

LAG returns the previous observed row; calendar adjacency is checked explicitly. The YoY query joins the same calendar month one year earlier. Missing comparisons remain NULL. Late-rate changes are percentage points, not relative percentage changes. There are 36 available MoM comparisons (one unavailable) and 25 YoY comparisons (12 unavailable).

| Month | Sales MoM (%) | Sales YoY (%) | Orders YoY (%) |
|---|---:|---:|---:|
| 2017-09 | +3.1044 | +14.1040 | -0.4046 |
| 2017-10 | -6.1009 | +2.4676 | +18.2995 |
| 2017-11 | -41.6278 | -40.1565 | +19.4073 |
| 2017-12 | -19.6205 | -51.4260 | +20.4765 |
| 2018-01 | -34.1848 | -67.7915 | +21.6619 |

Recorded orders increase while recorded sales decline in the final months. Compare like calendar periods with composition and coverage cautions; do not interpret these changes as verified business contraction or annual 2018 growth.

### BQ-13 — Historical operational review candidates

| Review sequence | Market / region / mode | Eligible | Late | Late rate (%) |
|---:|---|---:|---:|---:|
| 1 | Europe / Western Europe / Standard Class | 5,674 | 2,307 | 40.6591 |
| 2 | LATAM / Central America / Standard Class | 5,401 | 2,163 | 40.0481 |
| 3 | Europe / Western Europe / First Class | 1,516 | 1,516 | 100.0000 |
| 4 | Europe / Western Europe / Second Class | 1,875 | 1,513 | 80.6933 |
| 5 | LATAM / Central America / First Class | 1,382 | 1,382 | 100.0000 |

The first two groups contribute 4,470 late orders, approximately 12.40% of all observed late orders, despite below-overall late rates. All 23 First Class regional groups report 100% late among eligible orders. Across 92 region-mode groups, 47 have rates above the weighted overall 57.3127% and 45 below. The lower-quartile eligible-count reference is 132, with 23 groups at or below it. Keep denominators visible, especially for small populations. Review sequence is a deterministic volume-first ordering, not an approved priority score or prediction.

## 6. Additional diagnostic — Order-composition shift

The diagnostic first aggregates the item base by parent order and order month, then aggregates to month. It reconciles parent orders, item rows and quantities with the two monthly marts.

| Month | Parent orders | Items | Quantity | Items/order | Single-item orders (%) | Single-unit orders (%) | Max items/order |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2017-09 | 1,723 | 5,189 | 10,502 | 3.0116 | 21.3581 | 13.3488 | 5 |
| 2017-10 | 2,101 | 2,255 | 2,490 | 1.0733 | 97.0014 | 96.6207 | 5 |
| 2017-11 | 2,055 | 2,055 | 2,055 | 1.0000 | 100.0000 | 100.0000 | 1 |
| 2017-12 | 2,124 | 2,124 | 2,124 | 1.0000 | 100.0000 | 100.0000 | 1 |
| 2018-01 | 2,123 | 2,123 | 2,123 | 1.0000 | 100.0000 | 100.0000 | 1 |

All 37 diagnostic rows report PASS. The 6,302 observed orders from November 2017 through January 2018 each contain one item record and one recorded unit. This confirms a change in recorded order composition, not its cause. Source completeness, collection practices and actual purchasing behavior remain unverified. Investigate the transition using validated source/core profiling and descriptive EDA in Phase 6. Do not drop or impute these observations or alter the ETL without evidence.

## 7. Validation evidence

### Database execution

- Script 19: the supplied terminal output reported five successful shared-grain guards (37 monthly, 5 market, 23 region, 3 customer-segment and 4 shipping-mode groups), exit code 0 and rollback. The metadata output confirmed 18 standard mart views (8 logistics, 10 commercial).
- Script 20: the result file contains BEGIN, DO, every expected result set, completion message and ROLLBACK; all 37 composition rows report PASS. Its DO guard requires matching consecutive months, 51 category IDs, 118 product keys and 92 unique region-mode keys. The file does not include stderr notices or a process exit code; those are not independently asserted here.

### Independent result-file checks

The following checks were performed by parsing the two supplied text outputs, without querying the local database. Financial figures in these checks are rounded display values, not the full-precision warehouse validation values.

| Check | Observed evidence | Result |
|---|---|---|
| Monthly orders / eligible / late | 65,752 / 62,897 / 36,048 | Exact match |
| Monthly items / quantity | 180,519 / 384,079 | Exact match |
| Monthly displayed sales / profit sums | 36,784,735.01 / 3,966,902.97 | Display match |
| Category item count / quantity | 180,519 / 384,079 | Exact match |
| Category displayed sales sum | 36,784,734.99 (0.02 below displayed overall) | Within display rounding bound |
| Category displayed profit sum | 3,966,902.98 (0.01 above displayed overall) | Within display rounding bound |
| Category IDs and displayed sales between BQ-07/09 | 51 matching rows | PASS |
| Sum of displayed category shares | 100.0001% | Within rounding bound |
| Running-total series | 37 monthly amounts match BQ-01; cumulative values within display rounding bound; final 36,784,735.01 | PASS |
| MoM / YoY comparisons | 36 / 25 available; 1 / 12 unavailable; calendar keys, counts, change ratios and late-rate differences checked | PASS |
| Region-mode grain and ranks | 92 unique groups; all late rates and both ranks recomputed; review sequence 1–92 | PASS |
| Regional rollups | All 23 region totals match four corresponding mode groups | Exact match |
| Region-mode global orders / eligible / late | 65,752 / 62,897 / 36,048 | Exact match |
| Composition rows | 37 PASS; per-month parent orders, item rows and quantities match BQ-01 | Exact match |

Independently rounded category rows can differ from a rounded total. For 51 amounts displayed to two decimals, a conservative sum-versus-rounded-total bound is (51 + 1) × 0.005 = 0.26 source units. This explains the display differences without changing the established full-precision financial reconciliation tolerance of 0.0001 source units used by the mart tests. Do not apply that full-precision tolerance to already rounded output. The category-share rounding bound is 51 × 0.00005 = 0.00255 percentage points. Period comparison checks used a 0.0001 percentage-point allowance for printed percentage changes based on rounded amounts, and 0.00005 for late-rate changes based on exact counts. Prior mart validation evidence remains authoritative for full-precision amounts.

## 8. Recommendations and limitations

| Evidence | Recommended next investigation | Boundary |
|---|---|---|
| First Class has a 100% observed eligible late rate across 23 regional groups | Review scheduled duration definitions, source labels and calendar-day calculation | Not evidence that shipping mode causes delays |
| Standard Class contributes the most late orders | Review high-volume regional groups and compare rate and volume | No approved SLA or intervention target inferred |
| Recorded sales concentrated in a few categories | Compare product mix, volumes and recorded profit descriptively | No forecast or inventory optimization |
| Three products have negative recorded aggregate profit | Examine item-level recorded discounts and profit consistency | Small populations; no accounting loss or discontinuation conclusion |
| Late-2017 composition shift | Review source coverage and order-item/quantity distributions in Phase 6 | Cause unknown; retain observations |

The report uses the original historical snapshot; hard-coded preflight counts require review for future loads. Shared-grain checks establish join safety for the observed groups but do not replace Phase 5.7 cross-mart reconciliation. No statistical modelling, inference, forecasting or machine learning is included. Performance benchmarking remains Step 5.6.

## 9. Reproduce the results

From the repository root using Windows CMD and a configured local PostgreSQL instance:

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/19_business_logistics_queries.sql -o "%TEMP%\shipsense360_business_queries_19.txt"
echo Exit code: %ERRORLEVEL%
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/20_business_commercial_queries.sql -o "%TEMP%\shipsense360_business_queries_20.txt"
echo Exit code: %ERRORLEVEL%
```

Use the previously deployed warehouse and mart definitions. Do not recreate the warehouse, reload data or rerun completed ETL tasks for this report. Enter credentials locally. Keep raw terminal logs, raw data and credentials outside Git. This report retains only aggregate evidence and non-customer product identifiers.
