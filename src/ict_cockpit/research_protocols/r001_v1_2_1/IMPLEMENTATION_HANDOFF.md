# Dispatch 011 — Implementation Handoff: Calendar Evidence Sufficiency

**Authority:** Additive pre-outcome source-evidence clarification `ict-r001-calendar-evidence@1.2.1`. Preserve immutable `ict-r001-experiment-freeze@1.0.0`, `ict-r001-statistical-inference@1.1.0`, `ict-r001-sample-admission@1.2.0`. No market-outcome inspection or model/engine replacement.

## Normative decision
An archival vendor's **product-specific NQ CME Globex historical schedule** may satisfy the existing `exchange_calendar_full_window` gate if and only if its source-provenance, product mapping, complete applicable normal sessions and exceptions, timezone precision, correction handling and scoped date range have been documented and independently checked. Vendor approval is per artifact/version/date range, not permanent vendor certification. Report UNCERTAIN until required evidence is present. Don't credit bars or Status with independently proving schedule. Preserve all other v1.2 gates.

## Required vendor provenance receipt (machine-parseable)
- `provider`, `product_name`, `retrieved_at_utc`, `artifact_id`, `artifact_version_asof`, `sha256`, `license_terms_or_permission`, `source_url_or_correspondence`.
- `exchange=CME`, `platform=Globex`, `root=NQ`, `root_mapping_evidence` and relevant selected-contract applicability; document whether schedules are instrument-, product- or root-specific.
- `coverage_start/end` and enumerated scope gaps; list *every* applicable calendar date, not only holidays; effective-dated normal sessions, exception rule precedence, weekend/holiday semantics and any local/UTC date shifts.
- Date/time interpretation: IANA source zone, UTC offset and DST rules, interval inclusivity, session date and trade date alignment, 1-minute or finer effective resolution across 08:45–11:30 America/New_York.
- `collection_method`, `primary_exchange_source_class`, `last_update`, `correction_policy`, `unscheduled_change_handling`, `documented_exceptions`, `known_limitations`, `completeness_statement` specifying covered years, product, events, and how absence of listed exception is interpreted.
- Test against dated CME notices/SER and a deterministic selection of audit dates chosen **before** results. Store conflicts and quarantine impacted dates.

## Decision logic
For each NY date, source evidence must be PASS before calendar can be PASS. An incomplete vendor receipt => UNRESOLVED_CALENDAR, not a generic source exclusion nor zero-signal. An independently evidenced unscheduled closure => SCHEDULED_INELIGIBLE. If calendar PASS, still apply unmodified v1.2 gates for 33 bars, instrument Status/Definition, vendor `degraded`, raw contract and inherited states. Any verified Status trading halt => EXCLUDED_INTERRUPTED. Date status precedence remains v1.2, with full secondary reason flags.

No new admission from v1.2.1 until a real historical archive or independently reconstructible original CME calendar is provided and checked. No vendor data bought, API accessed or schedule claimed complete by this handoff.

## Minimum work package
1. Record frozen v1.2.1 artifact/hash without editing prior version bytes. Add a calendar evidence receipt validator to the *existing* reviewed-calendar/source QA owners if supported; do not create new research engine/DB.
2. Support full 2020–2025 schedule export and bounded coverage subsets; reject missing field classes, ambiguous local times, unsupported root, undocumented gaps/exception handling.
3. Compare a predeclared sample of regular dates, known holiday/special dates, roll-adjacent dates and any CME SER dates. Quarantine contradictions; do not infer NQ-specific findings from generic asset-class calendars.
4. Regenerate deterministic date/contract/source/admission manifest with hashes, version IDs and unchanged denominators. Full historical dates remain visible, including 626 weekends, 1 scheduled-ineligible date and 1565 currently unresolved calendar dates **as reported baseline**—do not assert unchanged totals after source arrival.
5. Before event/outcome calculations, report a blinded selection audit by year, month, weekday, roll adjacency, scheduled special day, source quality warning, Status availability; preserve all unknown/missing and chronological gaps.
6. Preserve holdout exposure constraints; even coverage checks on holdout must remain purely non-price/non-outcome and recorded in the exposure log.

## Alternate source policy
Full qualifying archival NQ export first. If no acceptable export, prospectively freeze a narrower CME-documented interval with its own date-selection receipt and limits, retaining v1.2 gates. If triangulating partial schedules, each date must possess adequate independent source evidence and exception-completeness assurance. Any relaxation enabling price/Status-inferred schedules requires **new version and separate exploratory-only cohort**, not permitted by this handoff.

## Synthetic acceptance
Use `SYNTHETIC_ACCEPTANCE_CASES.json` plus reference oracle `test_calendar_policy.py`. At minimum test: verified full vendor archive, generic holiday source rejection, missing exception/revision assurance, unsupported NQ mapping, DST ambiguity, full day scheduled closure, mid-window interruption despite valid calendar, unchanged degraded-vendor gate, bar gap despite calendar, shortened session after required window, bars+Status without calendar, coverage outside archival range.

## Quantitative decision gate
R3 nominal inference only if calendar-qualified admission and v1.1 sufficiency/robustness hold. R1 nominal confirmatory inference remains withheld for shared-donor reason regardless of calendar acceptance. Narrowed sample/generalizability and coverage selection must be reported explicitly; insufficient independent dates => descriptive/inconclusive. No claims of executable returns.

## External blocker and delegation
No verified NQ archive presently available. Aide-de-camp/operator may authorize **availability/quote inquiry only** or supply existing export. Ask vendor about 2020–2025 root/contract coverage, early/late/open/closures, emergency revisions, historical timezone/DST semantics, CME provenance, sample export, licensing and bounded price. Don't purchase without explicit authorization. Avoid more speculative calendar engineering prior to receiving data.

## Deliverables to Methodology/Aide-de-camp
Qualified/unqualified vendor receipt with field-level results, source conflict list, independent date audit, manifest counts and hashes, precise remaining unknown dates, selection/representativeness report, any genuine version conflicts. No hidden waiver or automatic data purchase/merge.
