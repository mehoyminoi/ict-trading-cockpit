# R001 frozen implementation — Dispatch 006

## Authority and status

Methodology `ict-r001-experiment-freeze@1.0.0` supersedes conflicting exploratory
Dispatch 004 conventions. Exact supplied JSON, rationale, cases, independent oracle,
handoff, relay and checksum manifest are preserved in
`src/ict_cockpit/research_protocols/r001_v1/`. All six manifest entries verified;
the unchanged independent oracle passes four methods. Normative JSON SHA-256:
`1afef452b5be1f300e1ddf165fd98e23288de55dd5f0825a6cdb7984f7e8d1be`.
This extends existing immutable research artifacts, without another database, Cockpit
schema/UI change, adopted process or execution permission.

## Conformance and limits

| Owner / capability | Implemented | Boundary |
|---|---|---|
| research_r001.py / cohort | Raw NQ contracts, .25 grid, UTC bar-open; C completes 10:05–10:55 NY; three closed bars, colors irrelevant | Old exploratory CLI remains for reproducibility, not frozen inference |
| Outcomes | Signed ticks from C close; 15m primary, 30m secondary; missing/boundary labels null | Not fills/P&L; entry-window expiry is not position exit |
| Coverage | Every calendar date enumerated; explicit dataset/contract/expiry mapping; 33 contiguous starts 08:45–11:25 | Calendar/expiry sources are attestations requiring independent verification; no gap fill or intraday splice |
| R1 | First event; prior 60 eligible dates; exact-clock no-FVG-yet risk set; pre-A 12-TR median; log caliper .5; nearest three, deterministic recency/contract ties | Borrowed case direction is counterfactual; unmatched is null; no outcome-based donor substitution |
| R3 | Online first vs skip-first/take-second; one each/day; no signal zero; both-event subset/exposure counts | Optional randomized policy omitted; all-events inventory descriptive |
| research_statistics.py | Paired NY-date moving blocks L20, 10,000 draws, seed 20261203; percentile CI, centered two-sided plus-one p; Holm R1/R3; exploratory L5/10/40 | P-value recipe and minimum 20-block sufficiency proxy are conservative implementation choices, not frozen numerical requirements |
| Donor dependence | Reuse/case-donor edges counted; connected-component bootstrap diagnostic | Shared donors withhold nominal R1/Holm inference. Graph bootstrap is exploratory, not a replacement for frozen primary CI; joint temporal/dependency inference remains a Methodology decision |
| Reporting | Per-partition/annual effects, exclusions, unmatched/no-signal/missing counts, fixed 10:15 momentum, secondary outcomes, variants ledger | Volatility-normalized secondary omitted pending exact formula; no automatic promotion |
| research_r4.py | 09:30 forecast; complete Asia/London/overnight/pre0930 features; 10–11 range in points; prior20 median, expanding OLS, alpha10 standardized ridge; chronological MAE | Exploratory. 20-date warmup, unpenalized intercept, mean fallback for constant OLS regressor, no negative clipping are explicit engineering conventions |
| Governance | Development 2020–23 / validation 2024–25; holdout QA computes no labels; unlock binds manifest/source/protocol/attestation; known QA dates cannot be omitted | Hashes cannot prove pre-exposure chronology or honest attestations. No untouched holdout certified |

R1 may use earlier development dates as donors for a validation case. Selection never
uses donor outcomes or formations after the case clock. R4 expands using completed
earlier dates, including prior validation observations, as an online forecast; training
dates are retained. No current target participates in training or scaling.

## Inputs and execution

Existing canonical bundles or verified Databento receipts use repeatable `--dataset`.
Each bundle represents one raw contract. Manifest `contracts` records dataset ID, exact
symbol, offset-aware last-trade time and source. `days` enumerates NY dates, selected
dataset, sourced exchange open/close/status, partition and any permitted exclusion.
Freeze the sourced day-contract/roll map before labels; do not select contracts using
future realized volume or outcomes. R4 needs prior 18:00 NY through 11:30 coverage.
Synthetic input examples: `tests/fixtures/research_r001/`.

```sh
python tools/research.py r001-qa --dataset tests/fixtures/research_r001/synthetic_dataset.json --manifest tests/fixtures/research_r001/synthetic_manifest.json --output /tmp/r001-qa.json
python tools/research.py r001 --dataset tests/fixtures/research_r001/synthetic_dataset.json --manifest tests/fixtures/research_r001/synthetic_manifest.json --output /tmp/r001-result.json
python tools/research.py verify-r001 --dataset tests/fixtures/research_r001/synthetic_dataset.json --result /tmp/r001-result.json
python tools/research.py report-r001 --dataset tests/fixtures/research_r001/synthetic_dataset.json --result /tmp/r001-result.json
```

Use fresh output paths: exclusive writes reject overwrite. `r001-r4` accepts the same
dataset/manifest/output flags; this short fixture correctly lacks overnight coverage.
Complete overnight synthetic fixtures are generated by tests. Artifacts retain source,
manifest, protocol and actual-code hashes, Git HEAD/dirty flag, actual recording time,
calculation ID and artifact ID. Dirty fingerprints, not HEAD alone, identify uncommitted
calculations. Verification rejects changed code/inputs/results. Restore the generating
revision to verify historical results after future engine changes.

## Evidence and next boundary

Tests exercise external oracle cases, timing/tick math, first/second policies, prior-date
matching, caliper, multi-contract mapping, missingness, DST, donor dependence, Holm,
deterministic blocks, hand-calculated linear/ridge results, outcome mutation, holdout
guards, artifact tampering and real CLI commands. No GUI/operator campaign requested.
Executed totals are in the leading PROJECT_STATE checkpoint.

[Public sample QA](RESEARCH_PUBLIC_SAMPLE_QA_V1.json) inspected real bytes solely for
structural validation. Unidentified contract/adjustment correctly blocks frozen research.
Known inspected dates are a versioned exposure registry; no market labels were computed.
This is not verification of an actual Databento/TradeStation export. Next: licensed raw
pilot with calendar/expiry/roll provenance, then reproducible larger partitions. Resolve
remaining inference conventions with Methodology before confirmatory interpretation.

Build verification: isolated wheel build succeeded and the extracted installed wheel
loaded the frozen protocol/checksum and exposure registry without the source checkout.
An initial no-build-isolation attempt lacked setuptools; standard isolated build resolved
that environment prerequisite. No unresolved regression failures remain. During development,
an outcome-mutation test was corrected to permit immutable whole-file dataset IDs to change
while still requiring donor selections/features to remain unchanged.
