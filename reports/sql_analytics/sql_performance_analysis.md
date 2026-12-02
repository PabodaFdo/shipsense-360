# SQL Performance Analysis

**Project:** ShipSense 360 | V3.0  
**Phase:** 5.6 — SQL Performance  
**Evidence date:** 2 December 2026 (UTC+05:30)  
**Status:** Benchmark and controlled experiment verified from supplied execution output; Git checkpoint pending.

## 1. Executive summary

Six representative analytical queries were benchmarked on the existing PostgreSQL 18.4 warehouse (initial validated Batch 173 snapshot: 65,752 orders and 180,519 items). The baseline included six estimated plans and 18 actual execution plans. All six queries returned their expected output cardinalities. The slowest observed baseline execution was 420.194 ms; this is not an end-to-end dashboard latency or production service-level measurement.

The order-composition diagnostic (P04) consistently spilled its order-level hash aggregation to temporary storage. A controlled experiment compared the identical SQL under transaction-local `work_mem` settings of 4 MiB and 16 MiB. The median server execution time decreased from 265.530 ms to 215.477 ms (18.85% reduction, 1.23x speedup). The candidate eliminated reported temporary-block I/O in all three runs and preserved the validated result set. The target hash aggregate used more memory: 26,641 kB versus 8,273 kB.

**Decision:** retain all 26 existing indexes, all 18 standard mart views and the default 4 MiB `work_mem` setting. The 16 MiB setting is a tested, optional transaction-local tuning technique for P04, not a global configuration change or a mandatory dependency of the query portfolio. No new index or materialized view is justified by the measured workload.

## 2. Environment and methodology

| Attribute | Observed value |
|---|---|
| Database | `shipsense360` |
| PostgreSQL | 18.4 |
| Laptop RAM | 8 GB (project environment) |
| Baseline capture | 2026-12-02 11:58:59.912238+05:30 |
| Experiment capture | 2026-12-02 12:04:01.40236+05:30 |
| `shared_buffers` | 128 MiB |
| Original `work_mem` | 4 MiB |
| `hash_mem_multiplier` (experiment) | 2 |
| `effective_cache_size` | 4 GiB (planner estimate, not reserved memory) |
| `max_parallel_workers` / `max_parallel_workers_per_gather` | 8 / 2 |
| `default_statistics_target` | 100 |
| `seq_page_cost` / `random_page_cost` | 1 / 4 |
| `track_io_timing` | off |
| Block size | 8,192 bytes |
| Transaction | Read-only, repeatable read |
| Transaction-local timeouts | Statement: 120 seconds; lock: 5 seconds |

The baseline script (`sql/queries/21_sql_performance_baseline.sql`) runs an estimated plan followed by three measured executions per query. The actual plan options are `EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, SUMMARY ON)`. Per-node timing is disabled to reduce instrumentation overhead; overall planning and execution times are retained. Reported execution times exclude planning time and client-side result transfer/rendering. Planner costs are relative units, not milliseconds.

The experiment script (`sql/queries/22_sql_performance_experiment.sql`) first executes exception-based result equality and snapshot assertions under both memory settings, serving as an unmeasured warm-up. It then runs A1, B1, B2, A2, A3, B3 on one repeatable-read snapshot. All six measured P04 SELECT statements were textually compared with the three original measured P04 statements and found identical. No caches were flushed, statistics reset, data modified, indexes created/dropped or persistent configuration settings changed.

## 3. Existing index review

All 26 indexes were reported valid and ready: 18 primary-key/unique indexes and eight supporting indexes. The following usage counts were captured before the baseline plans and are cumulative statistics, not query-specific execution counts.

| Supporting index | Column | Cumulative scans | Decision |
|---|---|---:|---|
| `idx_fulfillment_destination` | `destination_key` | 48 | Retain |
| `idx_fulfillment_order_date` | `order_date_key` | 46 | Retain; demonstrated P05 access path |
| `idx_fulfillment_shipping_date` | `shipping_date_key` | 18 | Retain |
| `idx_item_destination` | `destination_key` | 25 | Retain |
| `idx_item_order_date` | `order_date_key` | 35 | Retain |
| `idx_item_order_id` | `order_id` | 2,868 | Retain |
| `idx_item_product` | `product_key` | 232 | Retain; demonstrated P06 access path |
| `idx_item_shipping_date` | `shipping_date_key` | 5 | Retain |

All eight supporting indexes had nonzero counters. This does not establish the independent benefit of every index: usage depends on workload and statistics reset history. Constraint-supporting indexes are preserved for integrity as well as access. There is no evidence here justifying removal or additional indexes.

| Fact table | Heap bytes | Index bytes | Total bytes |
|---|---:|---:|---:|
| `warehouse.fact_order_fulfillment` | 9,297,920 | 10,952,704 | 20,283,392 |
| `warehouse.fact_order_item` | 26,894,336 | 38,535,168 | 65,462,272 |

Combined fact index storage is 49,487,872 bytes (47.20 MiB); total relation sizes also include auxiliary storage. More indexes would add storage and maintenance overhead during loads. Fact tables reported zero modifications since their last autoanalyze; several small dimensions had no recorded analyze timestamp. These statistics are observations, not a complete assessment of statistics quality or bloat.

## 4. Baseline benchmark results

Execution times in milliseconds, as printed by PostgreSQL. Median and range are descriptive summaries of three runs, not statistical estimates of production latency.

| ID | Query | Run 1 | Run 2 | Run 3 | Median | Min–max | Actual rows |
|---|---|---:|---:|---:|---:|---|---:|
| P01 | BQ-01 monthly cross-mart report | 204.919 | 273.796 | 177.847 | 204.919 | 177.847–273.796 | 37 |
| P02 | BQ-07 category ranking | 81.120 | 84.438 | 80.142 | 81.120 | 80.142–84.438 | 51 |
| P03 | BQ-13 regional shipping-mode review | 193.636 | 195.612 | 194.410 | 194.410 | 193.636–195.612 | 92 |
| P04 | BQ-01 order-composition diagnostic | 336.157 | 319.184 | 420.194 | 336.157 | 319.184–420.194 | 37 |
| P05 | Single-day logistics summary | 2.870 | 0.295 | 0.150 | 0.295 | 0.150–2.870 | 1 |
| P06 | Single-product commercial summary | 0.408 | 0.061 | 0.054 | 0.061 | 0.054–0.408 | 1 |

| ID | Root shared hits (runs 1/2/3) | Root temp reads/writes (each run) | Plan interpretation |
|---|---|---|---|
| P01 | 4,484 / 4,476 / 4,484 | 0 / 0 reported | Parallel fact scans, dimension hash joins, grouped summaries and merge join; no spill reported. |
| P02 | 3,327 / 3,324 / 3,324 | 0 / 0 reported | Parallel scan, product hash join, grouped aggregation and window ranking; memory sorts. |
| P03 | 1,229 / 1,223 / 1,223 | 0 / 0 reported | Parallel fulfillment scan, dimension joins, grouped CTE and rankings; single-batch aggregation. |
| P04 | 7,741 / 7,741 / 7,733 | 642 / 1,463 | Repeated full-history item scans and order-level HashAggregate; nine batches and spill. |
| P05 | 50 / 50 / 50 | 0 / 0 reported | Date dimension index lookup and fact bitmap index/heap scan. |
| P06 | 18 / 18 / 18 | 0 / 0 reported | Small product dimension scan and fact bitmap index/heap scan. |

The root buffer count already includes child operations; summing the same counts across the plan tree would double count access. Shared hits are block accesses, not unique pages. No shared-read blocks were reported in these measured plans; this is consistent with warm shared buffers, not proof of cold-storage performance. With `track_io_timing` off, temporary block counts do not quantify physical disk latency.

### 4.1 Full-history workloads

P01 and P02 use reasonable full-population scan and aggregation strategies. P01 processes both facts independently before joining their monthly summaries, retaining the correct reporting grain. P02 ranks 51 categories after aggregation; its root estimate matches actual output (51). Standard views allow the planner to avoid unused dimension joins. Do not force index scans for these full-history workloads.

P03 has a notable group-cardinality overestimate: 6,575 estimated versus 92 actual rows (71.47x). Its final HashAggregate used one batch and 305 kB of memory; no spill was reported. P01 and P04 also overestimated final monthly output (200 versus 37). These estimates warrant monitoring, not a claim that statistics tuning would necessarily improve runtime. No statistics or index change was made.

### 4.2 Selective index access

P05 filters on order date `2017-01-15`. The planner used `uq_dim_date` and `idx_fulfillment_order_date`; 56 actual orders matched versus 58 estimated at the bitmap heap scan. The query accessed 44 exact heap blocks and 50 shared blocks at the root. The matched population is approximately 0.0852% of the order fact.

P06 filters on source `product_id = 208`. A sequential scan of the small product dimension found one match; `idx_item_product` located 15 item rows in 13 exact heap blocks. The fact bitmap heap estimate was 1,530 rows (102x the actual count), yet the access path was effective on the observed workload. The matched population is approximately 0.0083% of the item fact. These results support retaining the two existing indexes, not a causal estimate of index speedup (no index-disabled control was measured).

## 5. P04 controlled memory experiment

P04 groups 180,519 item rows by order month and order ID into 65,752 order groups, then summarizes 37 months and reconciles order, item and quantity totals against the monthly marts. Its baseline inner HashAggregate had nine batches, 8,273 kB memory usage and 7,352 kB reported disk usage in every run. The root showed 642 temporary blocks read and 1,463 written. With an 8 KiB block size these are approximately 5.02 MiB of read and 11.43 MiB of written block volume, not unique disk footprint.

The experiment changes only the transaction-local memory setting. The original `work_mem` is 4 MiB (A); the candidate is 16 MiB (B). With `hash_mem_multiplier = 2`, their nominal hash memory budgets are 8 MiB and 32 MiB. Actual allocation may differ; `work_mem` is not a hard cap on total query or server memory.

### 5.1 Actual timings and resources

| Sequence | Condition | Planning (ms) | Execution (ms) | Root shared hits | Temp read | Temp written | Hash batches | Hash memory (kB) | Hash disk (kB) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | A1 | 1.611 | 250.183 | 7,741 | 642 | 1,463 | 9 | 8,273 | 7,352 |
| 2 | B1 | 1.605 | 210.166 | 7,757 | 0 | 0 | 1 | 26,641 | 0 |
| 3 | B2 | 1.685 | 238.127 | 7,757 | 0 | 0 | 1 | 26,641 | 0 |
| 4 | A2 | 1.859 | 265.530 | 7,741 | 642 | 1,463 | 9 | 8,273 | 7,352 |
| 5 | A3 | 2.556 | 266.588 | 7,741 | 642 | 1,463 | 9 | 8,273 | 7,352 |
| 6 | B3 | 1.598 | 215.477 | 7,757 | 0 | 0 | 1 | 26,641 | 0 |

Zero temp/disk entries mean no corresponding temporary I/O or disk usage was reported in the candidate plans; the single-batch aggregate confirms elimination of the observed spill. Memory and disk figures describe the target aggregation node, not the entire query or process.

| Summary | A: 4 MiB | B: 16 MiB |
|---|---:|---:|
| Mean execution (ms) | 260.767 | 221.257 |
| Median execution (ms) | 265.530 | 215.477 |
| Minimum execution (ms) | 250.183 | 210.166 |
| Maximum execution (ms) | 266.588 | 238.127 |
| Median planning (ms) | 1.859 | 1.605 |
| Final output rows per run | 37 | 37 |
| Order-level aggregate rows per run | 65,752 | 65,752 |
| Root estimated total cost | 42,697.90 | 28,609.09 |

- Median time saved: `265.530 - 215.477 = 50.053 ms`.
- Median time reduction: `(265.530 - 215.477) / 265.530 * 100 = 18.8502%`.
- Speedup factor: `265.530 / 215.477 = 1.2323x`.
- Target aggregate memory increased by 18,368 kB (17.94 MiB), from 8.08 MiB to 26.02 MiB, approximately 3.22x.
- All candidate execution times were lower than all baseline-condition execution times in this experiment.

The original P04 median of 336.157 ms is historical context only. The primary improvement estimate uses the interleaved experiment medians rather than comparing across different sessions. At 16 MiB, the planner also changed the commercial monthly aggregation from Finalize HashAggregate to Finalize GroupAggregate and the intermediate summary join from Hash Join to Merge Join. The improvement is the net observed effect of the setting and resulting plan, not an isolated causal estimate of the effect of disk spill alone.

### 5.2 Correctness checks

The experiment source uses an ordered JSONB representation of every P04 result row, then `IS DISTINCT FROM` to check equality across conditions. Both conditions must satisfy the following assertions before the measured runs can proceed:

| Assertion | Required result |
|---|---:|
| Result sets equal | Exact equality |
| Result rows / unique months | 37 / 37 |
| Composition checks marked PASS | 37 |
| Parent orders | 65,752 |
| Item rows | 180,519 |
| Quantity | 384,079 |

The supplied experiment output contains the completed validation `DO` block, all six measured executions, the completion marker, `ROLLBACK` and restored `work_mem` of `4MB`. The assertion outcomes are supported by successful continuation through the exception-based checks, assuming the provided script was executed as instructed with `ON_ERROR_STOP=1`. The individual NOTICE messages and process exit code were not included in the supplied output file; they are not presented as independently captured evidence. Both the original baseline and experiment outputs contain successful completion and rollback markers. No separate baseline process exit code was supplied either.

## 6. Final optimization decisions

| Component | Decision | Rationale |
|---|---|---|
| Existing warehouse indexes | Retain all 26 | Valid and ready; selective date/product access demonstrated; no evidence justifies index removal. |
| Additional indexes | None | Full-history workloads reasonably scan facts; selective workloads already use appropriate indexes. |
| Standard mart views | Retain all 18 | Current measured workload is modest; no refresh/storage tradeoff for materialization has been justified. |
| Original business SQL | Retain | No correctness changes or duplicated eligibility logic required. |
| P04 optional local tuning | Document 16 MiB experiment | Eliminated observed spill and reduced median execution time with identical results; increased memory consumption. |
| Global memory and planner settings | Unchanged | Single-query evidence is insufficient for server-wide tuning, especially on an 8 GB laptop. |
| Cardinality discrepancies | Monitor | P03 and P06 estimates differ substantially from actual rows without a demonstrated runtime blocker. |

For an isolated future execution of P04 where the tradeoff is appropriate, use a read-only transaction, set `work_mem` locally to `16MB`, execute the existing P04 SELECT from script 20 or 22, then roll back. The ordinary portfolio query remains runnable under the default configuration. Do not apply the setting permanently, force a scan method or add a new index merely to show an optimization. The performance experiment itself is the reproducible implementation of the tested optimization.

## 7. Reproduction

Run from the project root in Windows CMD with the local PostgreSQL instance available. Enter credentials interactively. Temporary output files remain outside the repository.

```cmd
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/21_sql_performance_baseline.sql -o "%TEMP%\shipsense360_performance_baseline_21.txt"
echo Exit code: %ERRORLEVEL%
psql -X -h localhost -p 5432 -U postgres -d shipsense360 -v ON_ERROR_STOP=1 -P pager=off -f sql/queries/22_sql_performance_experiment.sql -o "%TEMP%\shipsense360_performance_experiment_22.txt"
echo Exit code: %ERRORLEVEL%
```

Capture stdout/result files and terminal NOTICE/error messages separately if necessary; `psql -o` does not capture every diagnostic message written to stderr. A successful run requires the expected completion/rollback markers, validation assertions and exit code zero. The experiment additionally checks the original setting is displayed after rollback; compare it with the captured original session setting. Timings and plans may vary on subsequent runs. Snapshot-specific assertions need review if the warehouse population changes.

## 8. Limitations and Phase 5 handoff

- Evidence is supplied execution output from the developer's local database, not an independent connection to that database. Timings were extracted and recomputed from the supplied text. No unobserved result or persistent optimization is claimed.
- Three runs per condition, one local environment and a small historical snapshot are limited descriptive benchmarking. There was no cold-cache, concurrent-user, large-scale or Power BI end-to-end benchmark. Interleaving and warm-up reduce some order effects but do not eliminate them.
- `track_io_timing` was off; buffer statistics cannot be used to infer exact physical I/O latency. Node memory is not peak server memory. No benchmark compared indexes enabled versus disabled.
- No production SLA was defined. The existing design is retained for the observed workload, not guaranteed for every future workload.
- Phase 5.7 must consolidate reconciliation and test cross-mart grain, equivalent filter populations, unknown outcomes, zero denominators and fan-out. The performance experiment does not replace that work.
- Phase 5.8 must finalize the project documentation and Phase 5 exit gate before Phase 6 EDA. Statistical modelling and machine learning remain out of scope.

**Related deliverables:** `sql/queries/21_sql_performance_baseline.sql`, `sql/queries/22_sql_performance_experiment.sql`, `reports/sql_analytics/business_sql_analysis.md`, `docs/data_dictionary/business_kpi_dictionary.md`, and the existing logistics/commercial architecture and validation reports.
