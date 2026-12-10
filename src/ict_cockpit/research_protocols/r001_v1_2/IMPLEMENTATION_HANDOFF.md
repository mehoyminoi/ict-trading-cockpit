# Implementation handoff — R001 Sample Admission / Contract Mapping v1.2.0

**Scope:** Integrate additive sample-policy specification `R001_SAMPLE_ADMISSION_v1.2.json` into existing `research_source_readiness`, research_r001 preparation, QA, manifest and ledger owners. Preserve v1.0 and v1.1 immutable artifacts and original source archives. Do **not** create a parallel engine or recode outcome labels during this step.

## Algorithm and accounting

1. Load an explicit NY-date calendar table with exchange-verified per-product opening/closing schedule, provenance and a source revision. Emit a row for **every** calendar date in covered period, including weekends, holidays, and unknown dates.
2. Generate the deterministic quarterly lead-month mapping from CME's Monday-before-third-Friday rule; persist generated dates, raw symbol and rule version. Resolve each selected contract to historical Definition lineage before assessing price and Status.
3. For each scheduled full-window date, enumerate exactly 33 5m bar opens in `[08:45,11:30)` NY, enforce v1.0 exact coverage/QA, one selected raw contract, valid provenance, tick and close semantics. Do not create missing bars.
4. Reconstruct instrument-specific Status at window start from a valid snapshot or continuous transition chain. Apply transitions as half-open state intervals, compare overlap with `[08:45,11:30)` using UTC instants. `N` or clearly nontrading state anywhere => `EXCLUDED_INTERRUPTED`; unknown => `UNRESOLVED_STATUS`. Preserve raw action/reason/trading_event/is_trading, ts_event/ts_recv and ordering diagnostics. Contradictory states must be unresolved until investigated.
5. Resolve provider condition (`available`, `degraded`, `pending`, `missing`, `unknown`) separately for all required UTC dates. `degraded` => quarantine unless externally cleared at contract/time granularity; prior-date-only warning => conditional on verified inherited Status/Definition state. Preserve warning scope and any clearance evidence identifiers. No blanket waiver.
6. Compute `primary_status` by deterministic priority: `OUT_OF_COVERAGE`, `WEEKEND`, `SCHEDULED_INELIGIBLE`, `UNRESOLVED_CALENDAR`, `UNRESOLVED_CONTRACT`, `EXCLUDED_BAR_QA`, `EXCLUDED_INTERRUPTED`, `UNRESOLVED_STATUS`, `EXCLUDED_SOURCE`, `UNRESOLVED_VENDOR`, `UNRESOLVED_INHERITED_STATE`, `ADMITTED`. **Retain all applicable secondary reason flags** even when primary precedence masks them. Represent absent mandatory metadata as UNKNOWN.
7. Freeze and hash the complete date/contract/admission manifest before computing any FVG event, control, outcome or inferential statistic. Downstream event and control sampling must use identical admitted-date population. Excluded/unresolved dates break v1.1 contiguous eligible-date bootstrap segments.
8. Emit conservation accounting: total NY calendar dates = weekends + schedule-ineligible + calendar-unknown + candidate weekdays; and candidate weekdays = admitted + all excluded/unresolved subcategories. Report source-coverage intervals distinctly. Do not equate calendar weekdays with trading-eligible dates.

## Important risk — precedence does not override missingness

The primary-status precedence is for ledger partitioning only. An `ADMITTED` result requires **all** required gates pass. An incomplete Status stream is never cleared merely because the price bars are complete. Dates with multiple faults retain all faults in `reason_flags`.

## Required deterministic checks

- 33 valid bars plus `N` Status interval at 09:17–09:18 NY -> `EXCLUDED_INTERRUPTED` (including if no FVG occurred).
- `N` interval ending exactly at 08:45, otherwise complete/known `Y` window -> admissible, subject to all other gates.
- `N` starting exactly 11:30 -> no intersection with required interval.
- An explicit `N` minute within an otherwise complete outcome window -> whole date excluded, regardless of event result.
- 28 complete-bar interruptions in the supplied exception cohort must not be admitted solely from bar coverage.
- `degraded` required UTC date + no independent clearance -> `UNRESOLVED_VENDOR`; with validated unaffected contract/interval evidence -> may admit; confirmed NQ corruption -> `EXCLUDED_SOURCE`.
- Prior-date-only warning + valid midnight snapshot and complete lineage -> may admit with warning retained; missing inherited initial state -> `UNRESOLVED_INHERITED_STATE`.
- Unknown `is_trading`, no initial snapshot/chain -> unresolved; complete OHLCV alone never supplies market-status confidence.
- Contract selected Friday preceding March-2025 roll -> `NQH25`; Monday Mar 17 -> `NQM25`; Monday prior to June-2026 holiday expiry still uses Monday-before-third-Friday convention.
- Contract definition absent/ambiguous -> unresolved even with 33 valid bars.
- Weekend and scheduled closed count separately; a holiday with partial NYAM availability is decided by authoritative product/time schedule, not its holiday label.
- Known 2021-02-15 09:02 NY missing minute stays missing; do not fabricate price, collapse under calendar holiday or call it a data-feed failure without evidence.
- No source metadata or ambiguous warnings default unknown, not approved.
- Manifest is deterministically identical across runs, with source hashes and complete reasoning; no label computation is required for admission tests.

## Deliverables

Implementation should produce `sample_admission_manifest.jsonl` / equivalent existing native artifact, a machine-checked conservation report, event/control gate integration, synthetic tests and a source-by-source exception ledger. For the reported 69 weekday exceptions, deliver counts per terminal status and secondary issue class, **without looking at future labels**. Expose unresolved vendor/status cases rather than forcing closure.

Preserve original Status events, timestamps, Definition lineage, dataset condition dates, source warnings and vendor request scope. Do not change original protocol FVG timing, v1.1 uncertainty, frozen partitions/holdout, trading-risk authorization, or licensed archival handling.

**External evidence dependency:** CME product-specific historical calendar for each year; reliable provider Status snapshots/Definition lineage; contract-specific clarification of degraded UTC dates. The policy is frozen even if some dates remain quarantined.

**Repository boundaries:** Existing local research changes are reported uncommitted/unpublished on `feature/research-acquisition-workflow-v0`, base `79fdc92133c291240ee01f5a53c51ca660623656`. Verify exact current state and restore bundle before applying; no implicit branch/PR merge. Data acquisition and source QA may proceed independently.
