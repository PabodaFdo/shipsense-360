# ShipSense 360 — Phase 7.1 Environment and Architecture Checkpoint

**Date:** 2026-12-05 | **Version:** V3.0

**Status:** Steps 7.1A–7.1D assessed using developer-supplied execution evidence. Step 7.1E documentation, local Git verification and synchronization pending at preparation. This is a checkpoint record, not a Power BI implementation or release certificate.

## 1. Environment evidence (7.1A)

| Check | Observed result | Assessment |
|---|---|---|
| OS command | Microsoft Windows version 10.0.26300.9974 (Windows 11 reported) | PASS |
| Processor architecture | AMD64 | PASS |
| Power BI Desktop | 2.160.1151.0, 64-bit, November 2026 (developer reported) | PASS |
| PostgreSQL connector | Visible and connection dialog opens; Import and DirectQuery available | PASS |
| PostgreSQL client | 18.4 | PASS |
| PostgreSQL readiness | localhost:5432 accepting connections | PASS |
| Installed RAM | 8 GB | Recorded |
| Available RAM | 1.0 GB before optimization; 2.2 GB after | Minimum checkpoint met; limited headroom |
| Memory utilization | 87% before; 71% after | Recorded |

Power BI database authentication, PBIP save options, actual import/refresh performance and memory peak remain untested. The `pg_isready` result establishes readiness, not permissions or Power BI connectivity. No extra driver installation was required to open the connector dialog; actual provider connectivity is pending.

## 2. Repository checkpoint (7.1B)

Observed latest commit: `4ba9043 feat: finalize validated EDA and privacy remediation`.

- `HEAD`, `main`, `origin/main`, `origin/HEAD` pointed to the same commit.
- `git status` reported a clean working tree and local synchronization with the remote-tracking branch.
- `git rev-list --left-right --count HEAD...origin/main` returned `0 0`. No fresh fetch was performed at this inspection.
- No tracked files returned for `powerbi`, `screenshots` or `reports/powerbi`; the root directory listing did not contain `powerbi` or `screenshots`.
- Existing `.gitignore` protects the virtual environment, `.env`, Python/notebook/test caches, raw data and processed data. Power BI exclusions are to be added and checked during 7.1E.
- Two incidental CMD paste-control errors did not establish any repository change.

Historical Git privacy remediation and public release clearance remain pending Phase 9. Current-file remediation does not erase historical data. Do not rewrite history or change visibility during Phase 7 without explicit authorization.

## 3. PostgreSQL metadata (7.1C)

| Check | Observed result |
|---|---|
| Database / role | `shipsense360` / `postgres` |
| Server version | 18.4 |
| Transaction settings | Read only = on; repeatable read |
| Source objects | 11: two mart base views, two warehouse facts, seven dimensions |
| Column metadata | 151 records |
| Warehouse constraints | 34 reported: 9 primary, 16 foreign, 9 unique; validated flags true in the supplied constraint records |
| Mart view definitions | Both inspected |
| View date types | `date` |
| Commercial amount types | `double precision` |
| Customer identifier | Present in warehouse fulfillment fact; not in selected mart projection |

The SQL inspection was structural rather than a new full warehouse reconciliation. Windows console code-page mismatch (850 vs 1252) was observed; it did not prevent inspection of the supplied metadata. The prior validated 65,752 order and 180,519 item baselines are retained.

## 4. Calendar and source checks (7.1D)

| Metric | Observed result |
|---|---|
| Warehouse date members | 1,134 |
| Reserved unknown members / NULL dates | 1 / 1 |
| Known members with NULL dates | 0 |
| Distinct known dates | 1,133 |
| Earliest / latest date | 2015-01-01 / 2018-02-06 |
| Contiguous days / missing days | 1,133 / 0 |
| Unknown order and shipping date-key usage | 0 in each of four fact/date-role checks |
| YYYYMMDD matching / mismatching keys | 0 / 1,133 |
| Known surrogate key range | 7465–8597 |

The YYYYMMDD assumption was rejected; this is not a warehouse integrity failure. The key-convention SELECT was executed outside an explicit transaction, and ROLLBACK reported no active transaction. It was a read-only SELECT by operation; it did not meet the explicit transaction safety convention. The session was exited. No key regeneration or database modification was requested. Later focused mart validation was executed inside a read-only repeatable-read transaction and ended with ROLLBACK and session exit.

| Metric | Logistics mart | Commercial mart |
|---|---:|---:|
| Rows | 65,752 | 180,519 |
| NULL order dates | 0 | 0 |
| NULL shipping dates | 0 | 0 |
| First order date | 2015-01-01 | 2015-01-01 |
| Last order date | 2018-01-31 | 2018-01-31 |
| First shipping date | 2015-01-03 | 2015-01-03 |
| Last shipping date | 2018-02-06 | 2018-02-06 |

All 14 focused mart comparisons matched the expected results; transaction closure was observed. The selected date design uses actual dates, not surrogate date keys. The BI calendar is planned to contain 1,461 days (2015–2018); its creation and validation remain pending. No warehouse changes were made by the supplied inspection commands.

## 5. Architecture and outstanding limitations

The design selects Import mode, two narrow fact projections (20 and 16 columns), seven dimensions, 15 relationships (13 active, two inactive) and a shared calendar with order-date default and explicit shipping-date calculations. Total expected rows across nine source-backed tables: 251,648. This corrects an earlier arithmetic total of 251,647; it is not an observed model-row discrepancy. PBIP remains subject to actual save-format verification. See [Power BI architecture](../../docs/architecture/powerbi_architecture.md).

Outstanding: secure reporting role, effective access tests, Power BI connection, import, relationship implementation, DAX, SQL–DAX reconciliation, report pages and performance measurements. Maintain source amount precision and analytical limitations; never expose credentials or individual records in publication artifacts. Keep integration/recovery/incremental test flags disabled for the populated warehouse. Public release remains restricted; historical privacy screening is not exhaustive.

## 6. Milestone closure checklist

| Step | Status at preparation |
|---|---|
| 7.1A — Environment verification | Completed, limited memory documented |
| 7.1B — Repository checkpoint | Completed, remote-tracking comparison only |
| 7.1C — Source metadata inspection | Completed |
| 7.1D — Semantic architecture and storage mode assessment | Completed as a design checkpoint |
| 7.1E — Documentation and Git checkpoint | Pending local file placement, ignore checks, review, commit and synchronization |

Proposed commit: `docs: establish Power BI environment and architecture checkpoint`.

After the developer verifies the local files, ignore rules, commit and branch synchronization, record the Git evidence in the project conversation. This record intentionally does not invent the future commit hash or claim successful synchronization. Next implementation milestone: 7.2 — PostgreSQL connectivity and security.
