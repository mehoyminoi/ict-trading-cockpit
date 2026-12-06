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
