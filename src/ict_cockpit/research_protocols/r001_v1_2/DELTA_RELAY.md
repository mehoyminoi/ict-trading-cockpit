# DELTA RELAY — Aide-de-camp Dispatch 010

**Origin:** ICT Cockpit / Methodology | **Date:** 2026-12-06  
**Protocol:** `ict-r001-sample-admission@1.2.0`, outcome-blind additive policy to immutable R001 experimental v1.0 and statistical v1.1.  
**Status:** Methodology frozen; real historical date-by-date admission unresolved pending external source evidence. No event labels, returns or market outcomes inspected.

## Completed and evidence
- Resolved complete-bar/vendor-Status conflict, UTC-date vendor degradation, inherited state, roll mapping, calendar and denominator accounting. Produced normative JSON, human rationale, Implementation handoff, 24 synthetic admission cases, 24 quarterly roll entries (2020–2025), independent oracle. Four unit-test methods PASS, including all 24 acceptance fixtures and roll-boundary tests; no production engine tests claimed.
- Existing relay reports 259 focused tests PASS, 1,497 price-QA date candidates, 247,005 minute records / 49,401 five-minute bars; 69 weekday exceptions (15 initial nontrading, 36 in-window nontrading including 28 with full price coverage, 18 source/coverage including 9 required-date warnings, 8 prior-date-only warnings, 1 missing minute) plus 626 weekend dates. These counts were not independently re-derived in this task and do not equal final admitted sample.
- Vendor Status: `is_trading` is best-efforts Y/N/~; events distinguish halt/pause/suspend/trading; snapshots can carry state across UTC midnight. Databento UTC-date condition `degraded` means potential missingness/correctness problems, not automatic NQ-specific corruption. CME documents customary U.S. equity-index roll as Monday before third Friday; volume/actual roll decisions may differ.

## Frozen admission decisions
1. **Verified instrument-specific nontrading anywhere in 08:45–11:30 NY window:** EXCLUDED_INTERRUPTED for entire NY analysis date in primary R1/R3, even with 33 valid 5-minute bars. No arbitrary duration threshold. Applies symmetrically before event, first-vs-second policy, outcomes and matched controls. Preserve Status event/receipt times, action/reason, state intervals. Ambiguous Status: UNRESOLVED_STATUS, not excluded as demonstrated halt and not admitted.
2. **Required UTC date degraded:** quarantine UNRESOLVED_VENDOR until authoritative provider unaffected-NQ interval confirmation or independently acquired granular exchange-grade reconciliation with zero unresolved discrepancies. Confirmed NQ corruption: EXCLUDED_SOURCE. Missing/pending/unknown required metadata are not considered healthy. Dataset-wide flags alone do not prove NQ corruption.
3. **Prior-date-only warning:** not automatic exclusion. Admit only after verified inherited initial Status and Definition chain/snapshot, valid required-window conditions and all other gates. Unknown inherited state: UNRESOLVED_INHERITED_STATE. Preserve prior warnings and clearance evidence.
4. **Contract:** primary deterministic CME customary lead-month map. On each quarterly roll Monday before third-Friday expiry, NYAM analysis switches from expiring H/M/U/Z to next listed quarter. E.g. Friday 2025-03-14 NQH25; Monday 2025-03-17 NQM25. Use a single unadjusted raw contract per NY analysis date, no intra-window splicing, no future volume selection; Definition identity and actual source coverage required. Lagged features must use the selected contract or be missing.
5. **Calendar:** enumerate every NY date, including weekend/holiday/shortened/unknown/out-of-coverage. Exchange-verified product hours decide eligibility, not holiday name. Shortened after 11:30 may be eligible; closed during required window excluded. Explicit unknowns retained and break v1.1 contiguous bootstrap segments; valid admitted no-FVG days count as zero-signal, quality-excluded days do not.
6. **Freeze:** hash complete sample admission manifest and source/roll/calendar revisions **before labels**. Maintain all secondary flags even if one primary exclusion takes precedence. Audit counts and exposure explicitly.

## External references
- CME roll: https://www.cmegroup.com/trading/equity-index/rolldates.html
- CME historical holiday schedules: https://www.cmegroup.com/trading-hours
- Databento Status: https://databento.com/docs/schemas/status
- Databento definitions: https://databento.com/docs/schemas/instrument-definitions
- Databento conditions: https://databento.com/docs/api-historical/metadata/metadata-get-dataset-condition
- Databento warnings: https://databento.com/docs/api-historical/basics/warnings

## Explicit limitations / open external evidence
- Need date-specific historical NQ Globex holiday/special trading-hour schedule, especially 2021-02-15. The missing minute at 09:02 NY is established; cause is not. Do not recode as holiday, downtime or vendor failure without corroboration.
- Need source-valid inherited instrument Status/Definition state for prior UTC warnings, plus independent clearance for degraded required UTC dates. If clearance is unavailable, keep dates quarantined. No operator inference required.
- CME roll convention is primary research policy, not independently verified actual volume lead or optimum tradeable contract on every day. Potential selection/representativeness differences on roll dates must be reported; future sensitivity requires preregistration.

## Next actions / authority
- Implementation: integrate v1.2 into existing `research_source_readiness`/research_r001; retain immutable earlier protocols, source metadata and recovery bundle; construct calendar/contract/date ledger; test 24 fixtures + rolls; report conservation and all 69 weekday classifications without outcomes; proceed to frozen event/label calculations only after date manifest registered and holdout preserved.
- Aide-de-camp: coordinate artifact handoff, backup/recovery and publication boundaries; no data repurchase or user action currently needed.
- User: only if licensing, material irreconcilable source conflict, holdout governance or capital-risk decisions arise.
- No engine duplication, schema rewrite, model adoption, inference-policy change, portfolio advice, or trading-risk increase authorized.

**Confidence:** High in conservative reproducible admission and roll convention; moderate in ultimate clean-sample representativeness (to be quantified); unknown in how many quarantined vendor dates can be cleared, and in R1/R3 empirical effectiveness.
