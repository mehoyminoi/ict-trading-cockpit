# R001 Dispatch 011 — Calendar evidence sufficiency rationale

## Outcome-blind decision
Accept an independent historical **NQ-specific** archival calendar as a valid *carrier* of exchange-derived schedule evidence when its source chain, resolution, completeness and changes can be audited. Preserve R001 v1.2's requirement for independently substantiated scheduled availability. No vendor has been approved and no dates are admitted solely by this decision.

### Why this is proportionate
An exchange-operated API with a published one-year history window need not be the only place from which exchange-origin facts can be preserved. The originating exchange remains authoritative for its own trading schedule; a documented third-party archive can reproduce that history. A reconstructed commercial calendar is *not* automatically an exchange-certified original. Independently test special closures, adjustments, applicability to NQ, and completeness of exceptions. Tick Data publicly describes historical regular hours, holiday closures, late openings, early closes and date-effective Sessions.asc entries, but NQ-specific provenance/completeness are unverified and priced by inquiry.

Scheduled availability and actual trading availability are separate: scheduled availability constrains the expected trading opportunity; verified NQ-specific Status/Definition can show interruptions or unresolved state; valid five-minute bars establish observed price records but do not prove continuous tradability; quality warning clearance is independent. One source cannot silently fulfill all gates. The full v1.2 08:45–11:30 New York window remains necessary even if the calendar schedule extends longer.

### Negative assurance / revisions
A missing exception in a generic list is *not* a proof of ordinary trading. Require the vendor's stated historical inventory scope, effective-dated normal sessions plus exceptions, how source changes and unscheduled revisions are captured, and explicit limitations. Unscheduled events absent from an archive require other primary evidence (e.g. dated CME notice) when suspected. Contradictions quarantine affected dates. This is a research evidence adequacy decision, not a claim that every exchange message has been captured.

### Alternative paths, ranked
1. Full-period vendor NQ archive meeting the protocol; use original frozen R001 v1.2. Obtain quote, sample and permission first, no purchase implied.
2. Predeclared bounded, historically documented subsample from authoritative CME schedules/notice records, retaining full original population ledger and exclusion accounting. Less temporal breadth; original 2020–2025 generalizations not licensed. Choose dates by coverage/chronology before price outcomes, not by observed attractiveness. If any previously inspected outcome influenced date choice, label exploratory.
3. Dated historical NQ schedules reconstructed from multiple exchange notices and an archival source, only for individually evidenced dates with documented complete normal-session/exception coverage. A holiday notice and a price bar alone cannot certify all non-holiday days. Laborious and potentially biased to unusual days.
4. Propose new *separately versioned* weaker evidence policy for explicitly descriptive exploration, with separate cohort and outcomes embargoed until design is registered. This is NOT adopted now. It cannot provide formal v1.2 admissions, R1 confirmatory inference, or unchanged-population claims; no statistical correction repairs unknown coverage selection.

### Representativeness and inference
Reconcile all calendar dates, stratify by year/month/weekday/roll-adjacency/source-quality/status/calendar-coverage and show admitted vs unknown vs excluded. Compare *observable, outcome-blind* covariates (calendar, available QA indicators, coverage; careful not to leak holdout). Missing-by-source selection can correlate with holidays, unusual sessions, data outages and market stress. Even if inferred model outcomes are stable on admitted dates, do not extrapolate across unknown dates. Preserve temporal gaps for bootstrap block construction. If narrower coverage fails existing v1.1 block sufficiency thresholds, report descriptive/inconclusive; R1 nominal significance remains withheld under v1.1 irrespective of calendar completeness. R3 valid inference remains conditional on support and prior Holm family.

### Time and information
Retrospective QA may use post-hoc corrected schedule histories if that provenance is retained. A model's *predictive features*, however, may use only schedules/announcements available as of its decision time. This source acceptance does not authorize a historical alert to leak into model features.

### Historical evidence check (2026-12-06)
- CME Reference Data API documentation specifies access to one year of historical schedules and two years forward; no historical endpoint was queried.
- CME publishes regular/holiday product schedules and notes schedules can change; current pages are not proof of complete historical 2020–2025 NQ coverage.
- Tick Data offers historical calendar sessions including early closes/late openings and contract date records in machine-readable form. Published documentation does not establish the exact NQ extract, provenance claim, unscheduled correction history, terms, or price for this proposed inquiry.

Sources:
- https://cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/457217339
- https://www.cmegroup.com/trading-hours
- https://www.tickdata.com/product/historical-calendar-info/
- https://tick-data-s3.s3.amazonaws.com/pdf/File_Format_Overview_CalendarInfo.pdf

## Confidence
High: categorical source-evidence separation and unchanged safety gates. Moderate: third-party archive may provide a sufficient chain. Unknown: actual vendor NQ coverage, license, accuracy, corrections and available-date counts. No market outcomes assessed.
