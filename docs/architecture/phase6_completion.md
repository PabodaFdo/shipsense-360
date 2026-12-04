# ShipSense 360 — Phase 6 Completion Report

**Project version:** V3.0

**Phase:** Exploratory Data Analysis

**Validation date:** 4 December 2026

**Technical status:** Technical validation and documentation complete

**Public release status:** Restricted pending historical exposure remediation

## 1. Objective

Phase 6 transforms validated PostgreSQL analytical marts into reproducible descriptive business analysis, visualizations, and evidence-backed business insights.

The implementation preserves warehouse grain, validated KPI contracts, source financial amount semantics, and documented analytical limitations.

Statistical inference, forecasting, regression, and machine learning are outside the required project scope.

## 2. Implementation Milestones

| Milestone | Development activity | Status |
|---|---|---|
| 6.1 | Environment and repository checkpoint | Completed |
| 6.2 | Secure analytical data extraction | Completed |
| 6.3 | SQL–Python KPI reconciliation | Completed |
| 6.4 | Descriptive statistics and distributions | Completed |
| 6.5 | Logistics performance analysis | Completed |
| 6.6 | Commercial performance analysis | Completed |
| 6.7 | Temporal and order composition analysis | Completed |
| 6.8 | Outlier analysis and descriptive correlations | Completed |
| 6.9 | Business insight register and findings | Completed |
| 6.10 | Final EDA validation and documentation | Technical validation and documentation complete |

## 3. Analytical Architecture

The analytical workflow uses PostgreSQL marts as its validated data source.

Logistics extraction preserves one row per order, while commercial extraction preserves one row per order item.

The extraction implementation uses explicit column projections, controlled batched fetching, and a guarded read-only, repeatable-read database transaction.

The Python analytical workflow reconciles results with SQL reference values before performing downstream descriptive analysis.

Aggregate logistics and commercial results are compared through shared business dimensions without unrestricted fact-to-fact joins.

## 4. Validated Analytical Population

| Measure | Observed result |
|---|---:|
| Total orders | 65,752 |
| Eligible fulfillment orders | 62,897 |
| Late orders | 36,048 |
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
| Observed order months | 37 |
| Observed shipping months | 38 |

Order-date coverage extends from January 2015 to January 2018. Shipping-date coverage extends from January 2015 to February 2018.

Full-calendar-year order comparisons are restricted to 2015–2017. January 2018 is a partial annual reporting period.

## 5. Business Findings

| Finding | Validated result |
|---|---|
| Overall late fulfillment rate | 57.3127% |
| First Class late fulfillment rate | 100.0000% |
| Severe late orders | 4,908 |
| Overall cancellation rate | 4.3421% |
| Recorded line sales | 36,784,735.01 |
| Recorded net amount | 33,054,402.38 |
| Net recorded profit | 3,966,902.97 |
| Recorded profit-to-net ratio | 12.0011% |
| Positive profit offset by negative profit | 49.4691% |
| Sales contribution of eight leading products | 84.7233% |
| September 2017–January 2018 recorded sales change | -71.0039% |
| September 2017–January 2018 order count change | +23.2153% |
| Lower-profit-tail share of absolute negative profit | 84.5644% |

Financial amounts are expressed in source amount units and are not assumed to represent recognized revenue or realized accounting profit.

The detailed insight register contains 28 business insights: six logistics, eight commercial, six temporal, four outlier, and four correlation insights.

The 18 high-priority and 10 medium-priority investigation recommendations are qualitative rather than statistically validated risk scores.

## 6. Final Technical Validation

| Validation activity | Actual result |
|---|---|
| Dependency integrity | PASS |
| Targeted offline tests | 39/39 PASS |
| Fresh-kernel code execution | 38/38 PASS |
| Notebook source integrity | 71 cells compared; zero source changes |
| Saved notebook errors | 0 |
| SQL–Python KPI reconciliation | 4,853/4,853 PASS |
| Numeric reconciliation comparisons | 4,814 PASS |
| NULL parity comparisons | 39/39 PASS |
| Numerical tolerance violations | 0 |
| Maximum commercial financial difference | 0.00002358 |
| Analytical figure readability | 34/34 PASS |
| Selected written numerical evidence | 93/93 PASS |
| Business insight component coverage | 224/224 PASS |
| Consolidated report sections | 9 |
| Insight cross-reference coverage | 28/28 PASS |

The 4,853 reconciliation comparisons include the 925 monthly comparisons. These counts are not additive.

The selected written-evidence audit was repeated after fresh notebook execution and continued to pass all 93 comparisons.

## 7. Privacy and Responsible Publication

Current-file privacy remediation removed unnecessary individual transaction-example displays, cleared 20 saved output objects, redacted five local path output cells, and sanitized three Markdown cells.

The final screening found no prohibited tracked paths or exact current local password matches.

The remaining 11 notebook output pattern matches were classified through source-expression and structural diagnostics as metadata or aggregate analytical evidence.

One credential candidate was reviewed as a mocked test fixture.

All 34 reviewed embedded images matched the verified image identity fingerprint after fresh execution.

### Outstanding Historical Exposure

Earlier Git commits retain individual-order information and targeted historical notebook outputs.

Current-file remediation does not remove that historical content.

Public repository clearance remains pending historical exposure remediation and further publication safety verification.

No Git history rewrite, repository deletion, or force push has been performed.

Private development may continue while this release restriction remains open.

## 8. Analytical Deliverables

| Artifact | Repository location |
|---|---|
| Analytical extraction | `src/eda/extraction.py` |
| KPI validation | `src/eda/kpi_validation.py` |
| EDA notebook | `notebooks/eda.ipynb` |
| Extraction tests | `tests/test_eda_extraction.py` |
| KPI tests | `tests/test_eda_kpis.py` |
| EDA runbook | `docs/architecture/eda_runbook.md` |
| KPI reconciliation | `reports/eda/kpi_reconciliation.csv` |
| Business insight register | `reports/eda/insight_log.md` |
| Consolidated findings | `reports/eda/eda_findings.md` |
| Analytical figures | `reports/eda/figures/` |

## 9. Development Limitations

- Historical observations do not establish causal effects or future business performance.
- Source financial amounts and reported rates contain documented calculation differences and are preserved.
- Calendar-day shipping durations do not establish precise elapsed-time or final customer delivery performance.
- Historical reporting coverage does not establish complete source capture.
- Global outlier rules do not automatically identify errors, fraud, or avoidable financial losses.
- Profit-based outlier selection does not establish independent predictive risk.
- Descriptive correlations do not establish independence, causal effects, or statistical significance.
- Transaction read-only controls do not replace a dedicated least-privilege database account.
- The sanitized historical profiling notebook has not undergone a fresh execution following its publication-oriented modifications.
- Temporary final audit scripts were not retained as committed reproducibility tools.
- The privacy review does not constitute exhaustive historical secret detection or comprehensive public-release clearance.

## 10. Phase 6 Exit Gate

| Required exit criterion | Evidence | Status |
|---|---|---|
| Reproducible EDA notebook | Fresh execution of all 38 code cells | PASS |
| Verified analytical figures | 34 readable figures and image identity verification | PASS |
| Evidence-backed insight log | 28 insights with 224 required components | PASS |
| Interpretable business findings | Consolidated report, evidence audits, and documented limitations | PASS |
| Final repository checkpoint | Verify the final local commit and clean working tree using Git | Separate Git verification |

The technical exit criteria defined in the V3.0 project plan have been satisfied.

Final milestone closure is verified separately using the final local Git commit and working-tree status.

Public portfolio release is a separate restricted activity pending historical privacy remediation.

## 11. Phase 7 Handoff — Power BI and DAX

The next phase will implement:

1. PostgreSQL connectivity and analytical data preparation.
2. A documented semantic model with separate fact grains and shared dimensions.
3. DAX measures aligned with the validated Phase 5 business KPI contracts.
4. Executive Overview dashboard.
5. Shipping Performance dashboard.
6. Commercial Intelligence dashboard.
7. Geographic Analysis dashboard.
8. Appropriate filtering, drill-down, drill-through, tooltips, and navigation.
9. SQL–DAX KPI reconciliation and dashboard validation.

The existing warehouse, ETL pipeline, analytical marts, and EDA implementation will be reused without unnecessary reconstruction.

## 12. Final Assessment

Phase 6 establishes a validated descriptive analytics foundation for ShipSense 360.

The implemented workflow connects warehouse analytics, Python calculations, reproducible visualization, and documented business interpretation.

The next development objective is to translate these validated findings into a reliable Power BI reporting experience while preserving analytical definitions, limitations, and responsible publication requirements.
