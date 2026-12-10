# DELTA RELAY — Aide-de-camp Dispatch 007 / R001 Inference v1.1
**Date:** 2026-12-03 | **Status:** Pre-market-results statistical specification frozen; no empirical findings; no trade authorization.

**Objective:** Reconcile R001 v1.0 statistics after Implementation reports 115 focused / 1,447 total PASS. Reuse the existing unpublished research engine; source code of that unpublished implementation was not independently inspected here.

**Decisions:** R3 retains paired NY-date L20 moving-block bootstrap (10,000, seed 20261203, L5/10/40 sensitivity). R1 time-block interval retained only as conditional descriptive diagnostic where donor reuse or case/donor overlap can generate nonlocal dependence. R1 nominal confirmatory inference is withheld **for all v1.1 results** pending a preregistered/calibrated joint case/donor estimator. Shared donor dates and case/donor overlap are additional dependence failures. Connected-component donor bootstrap diagnostic only, not an inference rescue. Preserve full donor provenance/graph.

**P-value:** Accept approximate centered two-sided plus-one `p=(1+sum(|T*_b−T|≥|T|))/(B+1)`, not raw uncentered. Basic/reverse-percentile 95% CI becomes governing interval; percentile 95% CI reported as secondary. Discordance between nominal test and basic interval forbids advancement until explained. Not exact/calibrated for complex matching.

**Sample support:** 20 nonoverlapping L20 eligible-date chunks is necessary, not sufficient. Additional ≥10 informative chunks, ≥50 informative dates, finite nonzero bootstrap variability, annual support and sensitivity required. Inconclusive rather than significance from sparse samples. R1 additionally requires ≥80% first-event match coverage, ≥50 distinct donor dates, no reuse/case overlap and no donor carrying >5% of memberships. Coverage fails => no generalization beyond matched cases. No R1 nominal p-value under v1.1 even when reuse diagnostics pass; component diagnostic never unlocks inference.

**Secondary metric:** `Ynorm = signed15m_ticks / median(12 pre-A completed 5m TR_ticks)`. R1 each case/donor normalized with its own prospective denominator before differencing. R3 uses zero for true no-signal policy dates, not missing labels. Zero/incomplete denominator => missing secondary with reason, no primary cohort change.

**Multiple tests:** Preserve precommitted Holm family {R1,R3} size 2. If one test withheld, remaining eligible p is multiplied by 2 (capped at 1); withheld test has null p and reason. No treatment of a missing test as p=1 without status. R4 remains exploratory; randomized R3 selection omitted.

**Implementation artifacts:** `R001_STATISTICAL_DELTA_v1.1.json`, `IMPLEMENTATION_HANDOFF.md`, `STAT_ACCEPTANCE_CASES.json`, independent `stat_oracle.py` and tests, `RATIONALE.md`. Base R001 freeze v1.0 remains immutable with both hashes recorded.

**Validation:** 18 synthetic fixture rows evaluated through 3 unittest methods; all PASS. Tests verify p-value centering, CI arithmetic, normalized outcomes, donor sharing/overlap, support proxy, Holm family and no-event policy denominator; they do not prove sampling inference validity.

**No results:** No market data analyzed. No performance, causation or profitability conclusions. Any later result-driven change requires a new protocol version and genuinely untouched independent validation data.

**Dependencies:** Exact Integration adaptation to existing engine; licensed data and QA; holdout exposure governance; sample/donor feasibility. User involvement not needed for routine statistical choices. Escalate paid licensing, unresolvable normative conflict or any financial risk authorization.

**Next:** Implementation integrate additive v1.1 delta (not a new engine), preserve v1.0 source/hash, add focused tests, publish deterministic diagnostic reports, then analyze independent data only after QA and holdout lock. Prioritize conservative inconclusive outcomes over manufactured significance.
