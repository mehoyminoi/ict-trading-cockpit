# R001 sample admission and contract mapping — rationale v1.2.0

**Authority:** additive pre-outcome methodology policy for `ict-r001-experiment-freeze@1.0.0` and `ict-r001-statistical-inference@1.1.0`. This does not alter signal timing, labels, estimands, uncertainty rules or holdout governance. Decisions in this document are prespecified without inspecting market outcomes.

## 1. Separate independent quality dimensions

An uninterrupted 33-bar sequence over NY 08:45–11:30 is necessary under v1.0 but not sufficient: provider Status records can independently report that an instrument was not trading during part of a valid OHLCV bar. Likewise a provider-wide `degraded` UTC date is not evidence of NQ-specific corruption, yet bar completeness alone cannot clear possible missing/corrupt underlying observations.

Primary R1/R3 admitted dates must have: (a) explicitly established regular exchange schedule covering the entire window, (b) selected contract and unambiguous Definition lineage, (c) the v1.0 33-bar / price QA requirements, (d) verified instrument-specific trading availability throughout the window, and (e) sufficient vendor quality evidence for every required source UTC date. Every date, including rejected and unresolved ones, remains in the accounting ledger.

**Conservative rule:** a verified `is_trading=N` or equivalent instrument-specific nontrading transition at any instant overlapping [08:45,11:30) NY is an EXCLUDED_INTERRUPTED date, even if all 33 bars exist and the interruption is brief. No discretionary duration threshold. The rule applies to the *whole date*, consistently before screening FVGs, formation times, outcome windows, R3 policies or donor availability; do not selectively remove events by whether the interruption intersects a signal. Preserve interruption start/end, codes, vendor and provenance. An unknown status or unverified vendor transition is `UNRESOLVED_STATUS`, not proven interruption and not admitted.

This uniform whole-window exclusion deliberately restricts external validity to a clean continuously trading market. Publish full counts and compare omitted date characteristics *without viewing outcome labels*. Do not equate an excluded interruption with bad data, or ignore it in sample selection reporting. An exploratory, separately labeled interruption-inclusion sensitivity is possible in a later frozen protocol, not an ad hoc repair after results.

## 2. Vendor quality and inherited state

Databento's dataset condition is UTC-date-wide across an entire dataset and can be `available`, `degraded`, `pending`, or `missing`. `degraded` means potential missingness or correctness issues, not automatic NQ-specific corruption. `X-Warning` is a request diagnostic, not proof of a particular instrument's defect. Require exact normalized UTC-date conditions and warning scope, plus original request/response provenance; warning text alone is insufficient to identify affected minutes or symbols.

A `degraded` required UTC date defaults to `UNRESOLVED_VENDOR` (quarantine). It can be admitted **only** after a frozen, timestamp-specific and instrument-specific clearance, from (i) authoritative provider correction/coverage evidence identifying an unaffected NQ contract and interval, or (ii) an independently acquired, suitably granular and independent exchange-grade source confirming trade/quote continuity and values, with a documented reconciliation algorithm and zero unresolved discrepancies. Price bars and Status from the same potentially degraded publisher alone do not provide an independent clearance. If source evidence confirms NQ corruption/missingness, `EXCLUDED_SOURCE`. A `pending`/`missing` required date is not admitted; `missing` is excluded once confirmed, `pending` remains unresolved. If condition metadata are absent, default `UNRESOLVED_VENDOR`, not `available`.

A prior-UTC-date-only warning does **not** automatically exclude the NYAM date. Clear it if the 08:45 initial Status/Definition state is independently reconstructible using valid UTC-midnight snapshots or a complete authoritative transition chain with verified lineage, and no unresolved required-date issues exist. If the inherited state is uncertain, `UNRESOLVED_INHERITED_STATE`. Any prior-date degradation that affects actual required-window pricing or selected-contract lineage triggers the relevant stricter status. Preserve the prior-date warning even after successful clearance.

An unsupported or unknown `Status.action`/`is_trading=~` does not justify asserting tradability. Interpret vendor codes according to the published schema and verified records; do not derive trade availability from OHLCV presence. Conflict between a nontrading Status and active trades must be investigated and quarantined until resolved, rather than silently overruling one source.

## 3. Contract mapping

The primary NQ chain uses CME Group's *customary* U.S. equity index quarterly roll: switch to the next H/M/U/Z contract on the Monday before the calendar month's third Friday (New York trading **date**), starting with that Monday's NYAM. E.g. 2025-03-14 uses NQH25; 2025-03-17 uses NQM25. This is a convention chosen prospectively, not a claim that liquidity necessarily migrates that morning. CME explicitly allows participants to roll at other times, so a future volume-switch design would be a separately registered sensitivity.

Use a single raw, unadjusted NQ instrument for the entire research date and all its 08:45–11:30 bars. Bind raw symbol, publisher/instrument ID, Definition effective time and tick/expiration metadata. Do not splice individual 5m bars from different contracts, back-adjust data, or use future-day volume to decide the day's mapping. Warmup and lag features (including earlier bars where relevant) must refer to the same selected raw contract or declare the feature unavailable; they may not silently borrow the prior lead contract. Calendar roll date alone does not verify that the mapped contract's actual historical bars were licensed or present. Absent/ambiguous mapping is unresolved or excluded with explicit reason.

## 4. NY-date accounting

Enumerate every New York calendar date across the licensed research coverage and classify: WEEKEND; SCHEDULED_CLOSED; SHORTENED_OR_SPECIAL (with exact exchange schedule); SCHEDULED_FULL; CALENDAR_UNKNOWN. A holiday's name does not establish a full closure: many U.S. holidays had shortened CME Globex sessions. A date is eligible for this fixed-window experiment if an authoritative schedule establishes that NQ trading should cover the entire [08:45,11:30) window, even if the session closes early **after** 11:30; otherwise exclude schedule-ineligible or quarantine unknown. The 2021-02-15 missing 09:02 NY minute must not be recoded as a holiday absence merely from the holiday name. Exchange schedule should be registered before event/outcome computation.

Denominator: `admitted_clean_full_window` dates form the primary eligible-day denominator; admitted valid no-FVG dates count as zero-signal. `excluded_quality`, `scheduled_ineligible`, `unresolved`, `weekend` and `not_covered` must be separate, explicit mutually exclusive primary-ledger partitions, with multiple reason flags also retained. No excluded or unknown date is silently removed from chronological dependence accounting: preserve date ledger and break resampling continuity at inadmissible dates as prescribed by v1.1.

## 5. Timing and provenance

Window bounds and Status interval intersections compare UTC instants after `America/New_York` conversion. An interruption exactly ending at 08:45 or starting at 11:30 does not overlap the half-open interval. For all Status/Definition records retain `ts_event` and `ts_recv`; use the vendor-documented event-time ordering for reconstructed states, while separately auditing delayed receipt, snapshots and conflicting updates. Do not use future market outcomes or profitable-case identities to clear quality exceptions.

**No numerical market findings** follow from 1,497 price-QA candidates: they are not necessarily all analysis-admitted dates. The 69 weekday exceptions and 626 weekend dates remain source investigation cohorts, not a finalized analysis sample.

## References

- CME Group, Equity Index Roll Dates: https://www.cmegroup.com/trading/equity-index/rolldates.html
- Databento Status schema: https://databento.com/docs/schemas/status
- Databento Instrument Definitions: https://databento.com/docs/schemas/instrument-definitions
- Databento Historical dataset conditions: https://databento.com/docs/api-historical/metadata/metadata-get-dataset-condition
- Databento Historical warnings: https://databento.com/docs/api-historical/basics/warnings
- CME Group historical trading-hours/holiday calendars: https://www.cmegroup.com/trading-hours
