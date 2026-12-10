Current extension: [Dispatch 004 / R001 integration](RESEARCH_R001_INTEGRATION_V0.md)
adds an explicit completed-FVG inventory and offline Databento adapter using these same
artifact/validation owners. The original close-change artifact format remains supported.

# Reproducible research boundary v0

Engineering implementation under Aide-de-camp Directive 002 (2026-12-03).
This is an offline capability inside the existing Cockpit repository, not a second
application, Trade Plan, evidence database or replacement for Study. Schema 53 and
Alpha 0.7 remain unchanged. No strategy has been adopted or validated.

## What is usable

`tools/research.py` ingests one instrument/contract series in a strict CSV format,
retains exact source bytes, reports gaps, runs a versioned descriptive experiment,
and independently recomputes its result. It does not open application workspaces.
No broker, price vendor, live data feed, paid subscription or TradingView automation
is used. Providers may need an explicit adapter; vendor-specific CSVs are not guessed.

- `analysis/research.py` owns this data boundary and pure descriptive calculation.
- `analysis/market_time.py` remains the owner of New York/futures-day labeling.
- Existing Study/investigation, AMDX and competency repositories retain their ownership.
- Research files are external artifacts, not new competency evidence or trading authority.
  A future explicit association may reference their immutable IDs; none is fabricated now.

## Input contract

CSV header, in order: `timestamp,open,high,low,close,volume`.
Every timestamp must include a numeric UTC offset or `Z`. Naive timestamps are rejected;
normalization is UTC and display labels use `America/New_York` with seasonal offsets.
An explicit offset determines an instant; the importer cannot verify the vendor's local
clock correctness. Fixed UTC bar duration must be declared. Daily/session bars with
variable duration require a later adapter and are not treated as fixed 24-hour sessions.

Metadata JSON requires exactly the keys in `tests/fixtures/research/metadata.json`:
instrument, contract identity, adjustment/roll treatment, source, retrieval timestamp,
bar-open/bar-close timestamp semantics, interval_seconds, price_unit and coverage_note.
These are operator/source attestations, not independently verified facts. Continuous
contracts must disclose their roll/adjustment basis (including unknown); mixed-contract
files, corrected-history availability and licensing cannot be validated by this importer.

Reject missing/extra columns, non-finite values, invalid OHLC bounds, negative volume,
unsorted/duplicate/overlapping bars and empty data. Negative prices are allowed. Numeric
support is bounded to absolute values <= 1e15 and at most 12 decimal places, so fixed
34-digit Decimal calculations do not silently round supported price differences.
Gaps are reported, never filled, silently sorted or interpreted as exchange closures.
No tick-size alignment or exchange-calendar completeness is claimed.

The dataset ID fingerprints metadata, exact raw bytes and the independently reproducible
audit. Verification reparses the retained source and compares all derived content.
Source SHA-256 and normalized-bar SHA-256 are separate. Hashes detect accidental changes;
they are not signatures or proof of authenticity, licensing or prospective collection.

## Experiment v1: descriptive forward close change

Definition JSON requires exactly the fields shown in
`tests/fixtures/research/experiment.json`. It includes question, selection rule, stable
identifier, revision, engine, horizon, explicit UTC-offset sample interval and partition.
Selection and partition are declared before running; the tool cannot prove they were
chosen without knowledge of outcomes or prevent repeated holdout inspection.

Origins are bar closes in `[sample_start, sample_end)`. At each origin, the retrospective
label is `close[i + horizon] - close[i]` in declared price units. Every intervening bar
must be contiguous, and the outcome must remain inside the same interval. Gapped horizons
are excluded; missing end-of-partition outcomes are censored and counted separately.
No zero-fill, cross-partition borrowing or silent outcome-based row dropping occurs.
The final rows, counts, positive/zero/negative counts and mean are retained. Empty usable
samples return null mean, not zero. This is not a signal, return percentage, fill model,
P&L, win rate, confidence interval, setup classifier or performance endorsement.
Overlapping horizons are dependent observations. No independent sample-size claim follows.

`closed_bars_as_of` exposes only bars whose end is <= the selected historical instant.
It excludes an in-progress bar, but does not establish when revised vendor data was
available. Forward outcomes remain explicitly retrospective labels, separate from origin
time. This boundary is tested against future-data mutation; it is not a general secure
sandbox for arbitrary strategy code. No strategy callback is introduced here.

Result artifacts retain the complete definition, dataset ID, actual UTC recording time,
Python version and source digests for both calculation and reused time owner. The entire
artifact is fingerprinted. `verify` checks integrity and recomputes results against the
supplied dataset and exact engine source. A changed engine is rejected, not silently
substituted. Preserve the source commit and environment alongside artifacts for recovery.

Output is published from a flushed temporary file using an exclusive same-filesystem
hard link. Existing files/symlinks are never overwritten. Interrupted temporary files
are not published artifacts. The output parent must exist; filesystems without hard-link
support fail rather than falling back to unsafe replacement. This is not a full power-loss
or multi-host storage guarantee. JSON uses memory proportional to input size; large tick
archives and streaming/columnar storage are explicitly outside v0.

## Reproduce the synthetic demonstration

From the repository using its installed Python environment:

```bash
research_trial=$(mktemp -d /tmp/ict-research-XXXXXX)
python tools/research.py ingest \
  --csv tests/fixtures/research/bars.csv \
  --metadata tests/fixtures/research/metadata.json \
  --output "$research_trial/dataset.json"
python tools/research.py run \
  --dataset "$research_trial/dataset.json" \
  --definition tests/fixtures/research/experiment.json \
  --output "$research_trial/result.json"
python tools/research.py verify \
  --dataset "$research_trial/dataset.json" \
  --result "$research_trial/result.json"
```

Five invented bars yield four one-bar changes: 2, -4, 1, 4; mean 0.75 synthetic
price points; one censored origin. These are numerical oracles, not MNQ evidence.
These commands are automated by tests; no operator repetition is requested.

## Reuse assessment — completed capability versus remaining utility

Paths below are relative to `src/ict_cockpit/`; tests are in `tests/`. These are existing
owners, not proposed replacements. Acceptance counts and trial limits are in PROJECT_STATE.

| Existing capability | Owner / evidence | Useful now; important limit |
| --- | --- | --- |
| Investigations, captures, questions and findings | `database/study_task_registry.py`, `study_find_repository.py`, `study_question_repository.py`, `study_finding_repository.py`; `test_study_investigation_resume.py`, `test_study_findings.py` | Human research notes, chart evidence and resumption; not automatic statistical synthesis |
| Versioned AMDX definitions and explicit Study evaluations | `analysis/amdx_rules.py`, `database/study_criterion_repository.py`; `test_study_criterion.py` | Retained criteria/input/result meaning; no general OHLC strategy engine or validated classifier |
| Maintained calendar and run snapshots | `database/amdx_master_repository.py`, `amdx_run_calendar_repository.py`, `amdx_run_observed_repository.py`; corresponding repository/native tests | Reuse exact Expected/Observed interpretations and history; not proof they were available prospectively |
| Reviewed competency evidence and maturity | `database/competency_evidence_repository.py`, `competency_evidence_maturity_repository.py`; `test_competency_evidence.py`, `test_evidence_maturity.py` | Human-reviewed learning context; no justified automatic proficiency score or new eligibility threshold |
| Context predicates and imported news provenance | `context_rules.py`, `analysis/market_context_event.py`; E6/E7 tests | Explicit predicates/coverage and unknowns; not a live market-data feed or automatic setup qualification |
| Durable Study launch/recovery | `tools/open_cockpit.py`, `restore_study_workspace.py`, `verify_study_backup.py`; backup/restore/launch tests | Preserve authentic work and recover it; source data ingestion must not mutate those workspaces |
| Replay/manual clock | Main run model plus separately unmerged #117 | Existing historical rehearsal; #117 adds manually advanced reference, not price synchronization |

The missing research prerequisite was a reproducible market-data/calculation boundary,
not another revisioning framework. The first boundary is implemented here. Real-source
adapter/coverage proof and an agreed methodological experiment remain before useful
market findings can be claimed. Full TDA deck content and readable operational synthesis
remain workflow gaps; fixing them need not block independent data-quality work.

## Minimum next research infrastructure and authority

1. **Methodology:** select one falsifiable question, data resolution/instrument/contract,
   cohort and exclusion rules, outcome horizons, development/validation boundaries and
   treatment of missing/revised data. Definition of financial meaning remains separate
   from routine engineering. Candidate analytical rules stay unadopted.
2. **Engineering:** implement one source adapter against a real licensed sample; preserve
   source hashes, corrections, availability semantics, contract roll treatment, coverage
   and trading-calendar validation. No provider spending is authorized here.
3. **Experiment execution:** add only the approved descriptive measurements/detectors,
   with independent numerical examples, closed-prefix tests, partition/contamination
   checks and reproducible manifests. A registry of exposures is needed before claiming
   an untouched holdout; merely labeling a partition holdout is insufficient.
4. **Design/Roadmap:** connect useful result artifacts to the existing Study investigation
   and improve Review's preparation/decision/outcome reading, preserving original
   interpretation and source timestamps. Avoid a second evidence store or manual forms.
5. **Forward evaluation:** freeze candidate definition and evaluation protocol, record
   source arrival time and revisions, retain missed/unobserved intervals, and compare
   prospective observations with retrospective labels. Broker execution remains separate.

No full Trade Plan editor, automated AMDX classifier, proficiency score, broad dashboard,
chart reconstruction or completed weekly-process UI is a prerequisite to steps 1–3.
Unattended trading, broker integration, execution-safety simulation and cross-revision
analytics remain in the long-term definition, not silently removed or activated.

## Verification checkpoint

43 research tests PASS. Final cumulative gate: 1,375 PASS across 129 isolated modules,
109.15s; no failures/errors/skips/timeouts, all collected counts accounted for. The first
run exposed two pre-existing unavailable local-commit references in migration tests;
these were replaced by published v51/v52 source refs with explicit version assertions,
without removing rollback or old-reader tests. See PROJECT_STATE.md for exact refs and
runtime versions. Actual CLI exercised in subprocesses; native Help roadmap rendered and
inspected. No real market sample or new operator test is claimed. This is a local,
unpublished engineering checkpoint; existing application schema/trading behavior unchanged.
