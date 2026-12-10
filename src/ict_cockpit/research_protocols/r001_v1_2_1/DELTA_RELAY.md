# DELTA RELAY — Dispatch 011 / Calendar Evidence Sufficiency

**Origin:** ICT Cockpit Methodology. **Date:** 2026-12-06. **Authority:** `ict-r001-calendar-evidence@1.2.1`, additive pre-outcome clarification; preserve v1.0/v1.1/v1.2 unchanged. **Status:** Methodological source acceptance frozen; no new admitted market dates, data purchase or outcome inference.

## Decisions
- Accept historical CME Globex **NQ-specific** trading schedules delivered by an archival commercial provider *conditionally*, as carriers of exchange-derived evidence; vendor authenticity alone does not establish exchange completeness. Require written source chain, NQ product mapping, effective-dated normal and exceptional sessions, late opens/early closes/closures/unscheduled revisions, timezone/DST/date offsets, version/corrections, coverage inventory, completeness/limitations statement, machine-readable export, licensing and checksums. Independently audit against dated CME notices and preselected dates.
- Retain v1.2 independent calendar gate. OHLCV, instrument Status/Definition and vendor-quality states remain separate gates. No admission on vendor name, complete bars, generic holiday calendar or Status alone.
- Per-date UNKNOWN => UNRESOLVED_CALENDAR. Proven closure inside [08:45,11:30) NY => SCHEDULED_INELIGIBLE. After verified calendar PASS, full v1.2 bar/Status/quality gates still apply. Zero-event signal only for fully ADMITTED date.
- Use retrospectively corrected schedule for *sample integrity* only, preserving correction provenance; predictive model inputs remain subject to contemporaneous availability.
- No weaker alternate admission policy enacted. Future lower-evidence research requires separate version, cohort and descriptive-only restrictions, not a v1.2 waiver.

## Ranked resolution paths
1. Qualifying archival NQ 2020–2025 calendar with independently checked source chain; best coverage, potentially licensed cost.
2. Predeclared narrower interval with strong CME calendar evidence, unchanged gates; limits time/regime coverage and may fail block sufficiency.
3. Triangulated dated CME historical documents and archival schedule evidence, admitting only dates with independently documented complete normal + exception coverage; high effort/selection risk.
4. Separately versioned weak-evidence descriptive exploration, **not authorized**. Cannot support v1.2 formal admission or confirmatory claims.

## Evidence and limits
CME Reference Data API documents one year historical/two forward (documented standard scope, not queried live). Tick Data offers historical regular sessions, contract dates and holiday/exception files; its public description does not verify actual NQ 2020–2025 coverage, archive source methods, revisions, quote or license. No external archive purchased/inspected.

Implementation baseline as reported: 2,192 ledger dates; 626 WEEKEND, 1 SCHEDULED_INELIGIBLE, 1,565 UNRESOLVED_CALENDAR; **0 ADMITTED**. 1,497 price-QA candidates not the denominator. 298 focused and 1,623 full tests historically reported; not rerun here. No labels, R1/R3 outcomes, profitability or holdout exposure examined.

## Inference consequences
Admission can select for unusual holidays, market stress, vendor outages and year coverage. Preserve full ledger and stratify admissible, unresolved and excluded by year, month, weekday, roll proximity, source quality, Status and source class *before* outcomes. Narrowly selected periods do not justify 2020–2025 generalization. Gaps break v1.1 bootstrap blocks; insufficient blocks => descriptive/inconclusive. R1 nominal significance remains withheld under v1.1 regardless of calendar solution.

## Completed artifacts
`R001_CALENDAR_EVIDENCE_v1.2.1.json`, `RATIONALE.md`, `IMPLEMENTATION_HANDOFF.md`, `SYNTHETIC_ACCEPTANCE_CASES.json`, `test_calendar_policy.py`, `DELTA_RELAY.md`, checksums. Independent 12-case synthetic fixture test PASS (3 test functions). No production code changes.

## Next actions / user involvement
Methodology: send v1.2.1 handoff to existing Implementation owner, no engine rebuild. Aide-de-camp: pursue existing archive or approve *quote/availability inquiry only*; no paid purchase/account access presumed. Implementation: validate any returned NQ schedule receipt, audit and hash date ledger; do not calculate outcomes before sample admission. User only needed for purchase/licensing or material change to holdout/trading authority.

**Confidence:** High in source/evidence separation and reproducible gating; moderate in vendor feasibility; unknown actual coverage/cost/available samples or market efficacy.
