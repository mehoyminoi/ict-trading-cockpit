# Databento reference QA and first descriptive pilot — 2026-12-06

Extends Dispatch 009 at `5c7d781` on local `feature/research-metadata-qa-v0`.
No changes to frozen v1.0/v1.1 protocol bytes, calculation definitions, schema, UI,
Trade Plan, broker permissions or remote PRs. Original evidence and user workspaces remain intact.

## Implemented boundary

`analysis/research_metadata.py` and `tools/research_metadata_qa.py` validate downloaded
Definition/Status ZIPs without extraction/network/account access. The existing Databento
ingestion and R001 manifest/QA owners remain authoritative; no parallel engine/database.
The local kit includes the new command. All mutations produce a new output directory;
prior manifests, ingestion receipts and source ZIPs remain unchanged.

Supported scope: one explicit raw NQ contract and declared candidate open sessions within
metadata coverage. Validate archive bounds, duplicate members/JSON keys, complete vendor
size/SHA256 manifests, CSV identity/type, request range and formatting, receive/event
ordering, vendor conditions, tick size, consistent expiry, and an available definition at
session open. Require actual scheduled open/close transitions; repeated midnight snapshots
cannot establish endpoints. Retain snapshots for contradictory-state checks. Reject any
recorded interior nontrading/unknown state and contradictory close. No inferred closures,
holidays, multi-contract mapping, irregular-session support or absence-of-feed guarantee.
Status is provider best-efforts evidence. Failures require source review, not weakened gates.

Every reviewed date is QA exposure in the output manifest. Holdout inputs/unlocks are rejected.
The cumulative `known_exposure.json` now includes March 4–8, 2024 alongside the unchanged
previous public-sample dates. This changes an engine provenance hash, so prior results must
be reproduced with their recorded source revision; old artifacts are not rewritten.
The calendar-year name `validation` does not make this five-day pilot untouched validation.

Example (existing private receipt and original provisional manifest):

```bash
python tools/research_metadata_qa.py \
  --definition /path/to/definition.zip --status /path/to/status.zip \
  --ingestion /path/to/PRIVATE-ingestion-do-not-upload.json \
  --manifest /path/to/original-pilot-manifest.json --output /path/to/new-reference-qa
```

`manifest.json` is suitable for existing `research.py r001-qa` / `r001` commands;
`reference-QA.json` binds archives, selected member hashes, input/output manifest hashes,
ingestion ID, implementation hash, session evidence and engine QA. QA itself computes no labels.
No operator redeployment or repeat GUI acceptance is requested for this slice.

## Actual source evidence

- OHLCV ZIP SHA256 `4c03f86da32c3b5dc9de342bcc6c87b4e2987f4623b3e6ae5d9d2d0b8eb8771e`:
  NQH4, instrument 750/publisher 1, 6,570 one-minute rows, 1,314 complete five-minute bars.
- Definition SHA256 `43092d276acc07b3f0ab1a2f4ab424c8b0a7d29f93f9e15cc7b651af253f1082`:
  seven NQH4 records, 0.25 point tick, expiry 2024-03-15 13:30 UTC.
- Status SHA256 `f15875c2ac3ab944896b88675b8b240e56b35da38e597dad939c25c8779bb1d5`:
  33 NQH4 records; five sessions open prior-day 23:00 UTC and close 22:00 UTC.
- 54 metadata member size/hash checks pass; existing engine pre-label QA admits all five
  dates with zero exclusions. This resolves the pilot's previously unverified calendar/expiry.
- Provider references: [trading hours](https://databento.com/docs/examples/futures/trading-hours)
  and [status semantics](https://databento.com/docs/schemas/status), inspected 2026-12-06.
  Retrospective schedule verification is QA, never an event-time prediction feature.

Operator supplied a Databento support response allowing internal personal historical use,
retention/backups and private AI-assisted analysis, and uploaded the licensed archives.
This supersedes the earlier local-only/pending-permission premise for this private project.
It is operator-supplied licensing evidence, not a blanket commercial/live/distribution grant.
Old receipt boilerplate is retained as historical text rather than mutating its hash.
Licensing inquiries remain human-led, as requested by the provider.

## First pilot execution — QA/development only

Existing frozen R001 executed and reproduced on these five dates, without altering cohort,
control matching or protocol. Fourteen completed FVG events; all five dates have first and
second events; four matched first-event cases, one unmatched. Five donor uses span three
unique dates; maximum donor membership 60%, donor ESS ~2.27. No missing primary labels.
The 15-minute descriptive contrasts were R1 -41.875 ticks and R3 +48.8 ticks. These are
signed forward-close differences, not executable returns or evidence of profitability.
No causal, statistical, strategy-promotion or trading conclusion is justified.

R1 status remains WITHHELD_UNCALIBRATED_MATCHING_INFERENCE. R3 is descriptive/insufficient
support: zero complete length-20 chunks. Both adjusted p-values and governing confidence
intervals are null, family INCONCLUSIVE. No holdout was accessed. The five-day sample cannot
support R4 warm-up, so no forecasting run was added.

An independent Decimal checker, reading the original minute CSV without importing production
code, reproduces all 14 event times/sides/gap widths, 28 horizon labels and five
paired-policy contrasts. It does not independently establish donor matching or vendor truth.

## Validation and next boundary

175 focused research tests PASS, including 24 new reference/exposure tests. Initial focused
run emitted a third-party anyio pytest deprecation warning; no project test failed. Full
regression: 1,507 tests PASS across 134 isolated modules in 101.35 seconds; zero failures,
errors or skips. Four workers, offscreen Qt, third-party pytest autoload disabled. Recovery
receipts accompany the final checkpoint.

Next: freeze the broader day/contract map before reading research outcomes; obtain coverage
and quotes for corresponding Definition/Status metadata alongside the $11.19 OHLCV quote.
March 2024 metadata cannot certify 2020–2025 coverage. Confirm exact UTC endpoints. No purchase,
account access or publication authorized. Acquisition automation should orchestrate separate
schema jobs with explicit budget authority and immutable receipts, not create another engine.
Do not solve R1 joint inference or add GUI features as prerequisites. Preserve existing
statistical, exposure, future licensing and operator-approval boundaries.

## Broad-source audit extension (unpublished)

`archive(..., allow_symbol_reuse=True)` selects an explicit instrument ID while retaining
whole-member provenance and reporting excluded identities; overlapping receive spans fail.
`audit_status_clocks=True` is Status-only and records publisher-event/receive inversions.
It does not certify the affected session, modify timestamps or relax predictive availability.
`session(..., historical_nq_break=True)` requires real break boundary evidence for the
2020–2021 historical NQ break removed effective 2021-06-28 (CME SER-8788 section 5).
Strict defaults remain. The engine's frozen missing-bar/outcome continuity policy and
existing `assess()` behavior are unchanged. Multi-contract registration remains pending.
Provider timestamp semantics: https://databento.com/docs/conventions/common-fields-enums-types
Calendar source: https://www.cmegroup.com/notices/ser/2021/06/SER-8788.pdf

## Reproducible broad-source report

Run `tools/research_source_readiness.py --definition DEFINITION.zip --status STATUS.zip
--ohlcv-1m BARS.zip --map candidate-map.csv --output NEW-REPORT.json`. It verifies
source manifests, identifies contracts by expiry and instrument ID, applies the
existing historical session audit, and tests minute coverage of the frozen R001
input window. Price validation and outcomes remain NOT_RUN; output is explicitly
non-executable. Unknown calendar days and provider degradation remain distinct.
A full-day missing-minute count is diagnostic, not the R001 eligibility threshold.
Definition modification records retain provenance; activation is evaluated using
only definitions received by session open. Future revisions cannot authorize earlier
sessions. Candidate dates/partitions are validated before any source package is read.

## Candidate price validation

`--validate-prices` runs the existing Databento adapter only on structural-candidate
08:45–11:30 NY windows. It records hashes and counts, not prices or event outcomes.
The report remains non-executable; every inspected date is QA exposure. Original
archives are unchanged. Scheduled early closes after the required window may pass
only with observed source endpoints and interior-state checks; no closure is inferred
from absent data. Unresolved/source-degraded dates remain visible for sample design.

## R001 input-window scope

Use `--validate-prices --price-scope r001_window` to validate the frozen 08:45–11:30
NY window independently of full-session interruptions. Defaults and old diagnostics
remain available. The start state must be available by start; in-window interruptions,
late reports and clock ambiguity are not silently ignored. Source conditions still
apply. R4 overnight coverage and whole-day operational safety are separate questions.
The output remains non-executable; no empirical results or final cohort are implied.

## Weekday exception diagnostics

`research_source_readiness.exception_evidence(status_path, report)` binds the verified Status archive to the existing readiness report and preserves raw window-transition evidence without changing eligibility. Complete minute coverage and uninterrupted trading are distinct; brief recorded nontrading states require a documented sample-policy decision, not silent exclusion or automatic admission. Historical closure and source-condition judgments remain unresolved.

## Sample-policy boundary

Frozen R001 bar completeness does not explicitly prohibit every intra-bar Status interruption. The conservative source-readiness gate must not silently become a new analytical exclusion. `condition_scope()` distinguishes required UTC-date warnings from prior-date-only warnings, treating absent conditions as UNKNOWN; it does not clear eligibility. Final interruption, source-warning and roll policies remain pending before cohort registration.

## Dispatch010 supersession — sample admission v1.2

The formerly unresolved interruption/quality/roll policies are now frozen by `research_protocols/r001_v1_2`. Earlier checkpoint recommendations are historical. Required verified nontrading intervals exclude the whole date; ambiguous state stays unresolved. Required-date degradation requires independent clearance; prior warnings require verified inheritance. Existing readiness owners implement gate reduction, interval audit and hashed complete-date manifests; `research_r001.prepare` consumes an explicit `admission_v1_2` ledger with dataset/source binding. Legacy manifests retain historical semantics and do not claim v1.2. `tools/research_admission_ledger.py` creates a provisional, outcome-blind ledger from existing QA and exceptions; absent historical schedules remain unknown. No real-date admission or experiment follows from current price-QA alone.

## Daily source inheritance and reviewed calendar evidence

`verify_daily_reference_state` and `reference_state_audit` validate current-day vendor snapshots, lineage, required-date conditions and the instrument transition chain. They do not clear degraded required dates or assert independent feed completeness. `calendar_evidence` consumes explicit reviewed NQ Globex intervals; missing dates remain unknown. `calendar_evidence_v1.json` registers only CME SER-9499R for January 9, 2025. The admission CLI accepts these artifacts or builds a new reference audit from the original two reference archives; original outputs are preserved.

## Historical calendar acquisition boundary

CME's documented tradingSchedules API retains one historical year, so it does not directly cover the full 2020–2025 sample. Tick Data advertises archived per-market trading hours and holidays, but NQ coverage, price and exchange provenance are unverified. Historical exchange exports or an acceptable archival source are needed; generic holiday, reporting or settlement calendars are insufficient. No access, purchase or v1.2 relaxation is authorized by this discovery. See the current handoff for the bounded source-resolution question.

## Dispatch 011: reviewed calendar receipts (v1.2.1)

The immutable normative package is `src/ict_cockpit/research_protocols/r001_v1_2_1/`.
`research_source_readiness.calendar_source_receipt(receipt, day)` validates the handoff's
machine-readable receipt and returns PASS/FAIL/UNKNOWN with field-level diagnostics.
It is a review-record validator, not an automated certifier of source assertions.

The receipt includes the named metadata fields from the normative handoff plus:
- `source_class`: one of the normative evidence carriers; `calendar_dates`: every ISO date
  in inclusive coverage order; `scope_gaps` and `documented_exceptions`: ISO date lists.
- `iana_zone`, `resolution_seconds`, `interval_semantics`, `trade_date_alignment`;
  UTC `retrieved_at_utc` and `last_update`; explicit `known_limitations` list.
- `normalized_entries_sha256`: canonical research.digest of all registry entries belonging
  to this source, in registry order. The existing registry's intervals remain offset-aware;
  UTC is accepted, other offsets must agree with the declared IANA zone.
- `independent_review`: reviewer/time, `artifact_sha256`, `artifact_hash_verified=true`,
  `normalization_verified=true`, and `receipt_sha256` over the receipt excluding this review.
  These flags must reflect completed inspection of actual artifact bytes and normalization.
- `checks`: every normative archival_vendor_requirements key maps to `verified=true` and
  an `evidence` reference documenting the independent review. Generic assurances are not
  a substitute for the source requirements, even if a JSON object is structurally valid.
- `audit`: `selected_before_outcomes=true`, `preselected_dates`, and date-keyed `results`
  with `match=true` and a dated `primary_CME_reference`. All disclosed exception dates
  must also have results. `conflict_dates` retains affected unresolved source conflicts.

Place this reviewed receipt in the existing registry source's `receipt` field. New complete
session coverage requires it. Legacy directly reviewed CME nontrading notices retain their
limited exclusion semantics. No actual vendor receipt is registered by this implementation.
Do not set review flags merely to make validation pass. An actual source review precedes
manifest generation; retain source bytes, permission and hashes separately from code.
The existing ledger CLI and all noncalendar gates remain unchanged. See HANDOFF for tests,
unchanged real counts and the outstanding external evidence dependency.

## Dispatch012: outcome-blind admission audit and comparison

`tools/research_admission_audit.py` reads existing admission manifests only. It never
opens prices, executes experiments or changes admission. Example:

```sh
python tools/research_admission_audit.py --manifest admission.json --baseline prior-admission.json --output audit.json
python tools/research_admission_audit.py --manifest admission.json --baseline prior-admission.json --verify audit.json
```

Omit `--baseline` for a single snapshot. Outputs are exclusive and never overwrite an
existing file or symlink. Verification requires the same inputs. All nine v1.2.1 reporting
strata conserve dates/admitted counts; secondary flags overlap. Every date and chronological
status span remains visible. Scope additions/removals, source hashes, provenance-only changes
and altered secondary reasons are reported even when primary counts stay identical.
The +/-5-calendar-day roll bins are descriptive only; spans are not bootstrap chunks.
Shortened-session cause is not inferred from window insufficiency. Report integrity does
not establish source truth, statistical sufficiency, zero-event findings or execution authority.
All frozen protocols, noncalendar gates and holdout restrictions remain unchanged.
The existing kit includes this command; wheel packaging includes all frozen policy versions.
