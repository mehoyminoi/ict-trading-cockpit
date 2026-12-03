# Dispatch 004 — R001 integration and data feasibility

2026-12-03. Local implementation; no publication, market finding, adopted rule or execution permission.
Extends [the existing reproducibility boundary](RESEARCH_REPRODUCIBILITY_V0.md), not a second engine/database.
Main remains `0a10928b3200490848816f1653920446b31db250`; draft #116/#117 untouched.

## Recovered Methodology authority and reconciliation

Read the actual R001 `RESEARCH_PROGRAM.md`, `IMPLEMENTATION_HANDOFF.md`, and
`fvg_event_study.py` from the ICT Cockpit project files, each version 1. They are external
reference artifacts, not adopted Trade Plan definitions. Their identities/hashes are in
`RESEARCH_R001_SOURCES.json`. Original bytes accompany the recovery archive, not a new
canonical specification in this repository. Spreadsheet observations reported in R001
were not independently re-audited here.

Direction: R1 event information and R3 selection first, R4 session forecasting next;
R2 sweep contribution after baseline verification; R5 execution realism later; R6–R8
context/drift/Asia deferred. Existing Study, AMDX, Replay, Review, predicate and revision
owners remain intact. No additional operator smoke campaign is requested.

**Prototype differences requiring Methodology review before market inference:**

- Prototype filters third-bar OPEN 10:00–10:50 (completion 10:05–10:55); prose says
  completed formations in 10:00–11:00. This implementation explicitly declares third-close
  `[10:00,11:00)` NY, admitting a 09:55–10:00 third bar. It is a candidate inventory
  convention, not a silent resolution of the scientific cohort. A 10:55–11:00 completion
  is excluded; the entry-window endpoint is not a required position exit.
- Prototype's `horizon_bars=3` uses next-open reference and a later bar's CLOSE: a
  20-minute close endpoint after that next-open boundary. This inventory explicitly uses
  third close → close 15 minutes later for h=3. That reference is not a tradable fill.
- Prototype's `fixed_1015` label actually becomes available at 10:20; new fixed controls
  have completed-bar decision times 10:15/10:30. Momentum is C.close minus A.close.
- Prototype loops over candidates with available future bars. New first-event flags are
  assigned before checking outcomes; missing outcomes never select the next convenient winner.
- No prototype code was imported as an authoritative rule. Decimal arithmetic and existing
  research datasets, hashing, timestamp parsing and exclusive writes are reused.

## Implemented owners and bounded semantics

- `analysis/research_fvg.py`: contract-specific unadjusted NQ, tick=0.25; three adjacent
  completed 5m bars; strict nonoverlap gap >= tick. Candle colors are not a filter.
  All events plus first-overall and first-per-direction flags; twelve possible completion
  times/day. Close-referenced directional displacement and three-completed-bar mean-range
  normalization; zero scale produces null. Controls: every five-minute momentum origin
  and fixed 10:15/10:30 momentum subset. Controls may overlap events; they are deliberately
  **not** a matched estimate of incremental value, an equal-risk strategy or a no-trade P&L series.
- `analysis/research_databento.py`: offline pretty-price/ISO-time, mapped-symbol OHLCV-1m
  CSV adapter. Requires exact declared instrument/publisher IDs, rtype 33 and one raw
  contract. Retains vendor bytes, manifest, source checksum, code fingerprints, derived
  canonical dataset and omitted partial buckets. All five constituent minutes required;
  no interpolation, sorting, continuous stitching or implicit no-trade-minute filling.
- `tools/research.py`: adds `ingest-databento`, `fvg`, `verify-fvg` to the existing CLI.
  Provider receipt can be passed directly to FVG commands and is reverified. No network
  client, credentials, UI, database, migration or broker operations added.
- Result calculation IDs are deterministic; actual UTC recording time and receipt IDs
  differ on repeated runs intentionally. Both raw ingestion and calculation artifacts
  must be retained. Hashes detect changes, not independent truth or trusted timestamps.

Each manifest records a contiguous list of NY dates, including closed and unknown days,
with contract, source, retrieval time, and explicit open/close bounds. No dates inferred
from observed bars or from weekdays alone. Synthetic/attested source status stays visible.
Known session/partition boundaries exclude unsupported detection windows; missing bars
exclude the day's primary cohort, while observed candidate rows remain auditable. Outcomes
are separately censored or missing. Every included event uses information available by
its completion for classification; coverage eligibility is retrospective QA, not an
available-at-decision predictor. No-event != no-trade != missing-data.

Single-contract jobs reject continuous symbols, off-tick prices, mismatched calendars,
nonintegral contract volume and sessions after declared expiry. Exact last-trading-time
must be represented by the supplied session close; expiry DATE alone is not its proof.
No automatic roll series exists. For multi-year jobs, freeze a day→contract map, run each
contract partition separately and validate no duplicated/missing dates before aggregation.
Never choose today's contract using today's completed volume; a volume rule would need
prior-session evidence. CME customary roll dates are a feasible candidate alternative,
not automatically adopted. Exchange calendar/contract facts still need acquisition/QA.

## Minimal executable example (synthetic only)

From repository root, in a new output directory (commands never overwrite):

```sh
mkdir -p /tmp/ict-r001-example
python tools/research.py ingest --csv tests/fixtures/research/fvg/bars.csv --metadata tests/fixtures/research/fvg/metadata.json --output /tmp/ict-r001-example/dataset.json
python tools/research.py fvg --dataset /tmp/ict-r001-example/dataset.json --definition tests/fixtures/research/fvg/experiment.json --output /tmp/ict-r001-example/result.json
python tools/research.py verify-fvg --dataset /tmp/ict-r001-example/dataset.json --result /tmp/ict-r001-example/result.json
```

Fixture contains invented ascending prices: 12 bullish events, first event gap 2 points,
15-minute directional displacement 6, normalized displacement 3. These are numerical
oracles, not historical market observations. Negative/reversal, no-event and missing-data
cases are in automated tests. See [data feasibility](RESEARCH_DATA_FEASIBILITY_V0.md).

## Remaining scientific boundary

Before any claimed R1/R3 effect: freeze event-window convention, primary horizon(s),
normalization, first-overall vs direction variants, same-time/direction/volatility control
pool, seeded matching/replacement and exposure weighting, no-trade interpretation,
partition/purge/embargo policy and multiple-comparison budget. Implement day/block
uncertainty and all-variant reporting only against that frozen protocol. R4 needs complete
prior-session coverage/features; those are not provided by this NYAM inventory. MFE/MAE,
reach probabilities, randomized controls, equal-risk selection comparisons, inferential
statistics, cross-contract orchestration and live forward evaluation remain unimplemented.
Do not label this inventory a completed R1/R3 test. No signal profitability assessed.

## Recovery and next checkpoint

The original d89d8bb complete-history bundle restores without GitHub when cloning with
`-b feature/research-reproducibility-v0`; the bundle has no default HEAD. Its patch applied
at main reproduces tree `ae21e1c7b1ea21d0f714916baefca2cce4a62c7e`; 43 research tests passed
in the restored checkout. Recovery ZIP includes SHA256SUMS and independent instructions.
A final cumulative bundle/patch will preserve this integration and external R001 references.
Remote preservation still needs explicit authorization: push the exact final commit on its
new branch only; no PR or merge is necessary for that narrow backup action.

Next: authorized licensed pilot + frozen Methodology cohort/control contract, then source QA,
precommitted descriptive experiment and dependence-aware comparisons. No UI prerequisite.

## Executed validation

79 focused cases PASS, including actual CLI round-trip from provider CSV to inventory and
reproduction, negative outcomes, future mutation, DST, zero-event/missing/closed/unknown
days, shortened sessions, partition censoring, expiry, invalid grid, mixed contracts, raw
encoding rejection and tampering. Full regression: 1,411 PASS / 130 isolated modules /
106.70 seconds / four workers; no failures, errors, skips or timeouts. No market-data
quality or human usability acceptance inferred. Original d89 recovery separately passed 43.
