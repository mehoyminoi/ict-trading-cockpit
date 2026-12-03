# R001 freeze v1.0 — Implementation execution handoff
**Directive:** Aide-de-camp Dispatch 005. **Task:** Integrate the attached frozen protocol into the **existing** compatible market-data/reproducibility foundation; do **not** create a second production research engine.

## Inputs and precedence
1. `R001_EXPERIMENT_FREEZE_v1.0.json` is the normative machine-readable experimental definition. SHA256 recorded in `MANIFEST.sha256`.
2. `RATIONALE.md` explains scope, estimands, leakage protections and decision limits. If ambiguous, report precise contradiction rather than silently broadening model variants.
3. `REFERENCE_CASES.json` and `test_reference_cases.py` provide small independent synthetic oracle cases. Four Python unittest methods pass; fixture checks do **not** establish data-source or research correctness.
4. Retain R001 research charter and the existing code's canonical ingest/immutability, closed-bar, partition, and reproducibility semantics. Current implemented foundation is *operator-reported*: strict OHLCV ingestion, immutable hashes, closed-bar boundaries, partition-constrained forward labels, gap exclusions, recomputed artifacts, 43 new tests/1,375 total passing. Its actual current unpublished source was not available in this Design session. **First verify existing owners and tests**, integrate there, and report any precise contract conflict.

## Work package: substantial, bounded, delegated
A. **Contract adapter and QA (no new engine):** Resolve current data model field names; normalize exact UTC bar-open and New York time, tick grid and contract continuity; enforce 08:45–11:30 local daily completeness. Ensure calendar/roll/missingness exclusions are declared **without future outcome-based decisions** and distinguish ineligible vs valid no-event dates. Freeze ingestion/source hashes and analysis partition manifests.
B. **R1 event and control engine:** Enumerate all A/B/C completed 5m patterns; close(C) time 10:05..10:55 NY; min 1 tick; both earlier bars may precede 10:00; event mark C.close; label +15m (primary), +30m exploratory using exact closes/strict future partitions. Select first per NY date and include no-event dates. Implement prior-date exact-clock, lagged pre-A-volatility risk-set donors and deterministic selection, match provenance/coverage and donor reuse. Implement independent fixed 10:15 momentum benchmark (not labelled exact-exposure matched) with daily zeros for flat/no-event.
C. **R3 policy comparison:** Implement online first-event vs skip-first/take-second, one selected event per date maximum; keep missed/no-event/one-event dates in calendar denominators. All-events inventory is descriptive only. Optional fixed randomized 50% online selection with 128 frozen seeds, exploratory and never optimized.
D. **Inference and reports:** Day-level paired differences, dependence-aware block uncertainty with donor-reuse caveat, Holm correction across R1/R3 confirmatory family, yearly/subperiod estimates, missingness and match coverage, signal frequency and zero days, negative and null findings, signed ticks clearly **not P&L**. A nonidentifiable matched cohort or invalid dependence estimate must result in `INCONCLUSIVE`, not significant claims.
E. **R4 optional bounded lane:** Only after sufficient trustworthy overnight bars and independent chronological feature engineering. Pre-09:30 features to predict 10–11 range, training-only transformations, rolling/volatility baselines, MAE; separate exploratory conclusion and holdout. Do not combine R4 with R1/R3 p-value family without registering a revised protocol before results.
F. **Reproducibility:** Include protocol checksum, input manifest SHA256, code SHA, exact partition/holdout policy, program invocation, exclusions, per-date event inventory and controls, reference prices and labels with lookahead audit, all tested variations and bootstrap seeds. Run on synthetic fixture data first; only once licensed market data are available, run discovery and report all results; no fabricated findings.

## Adversarial acceptance requirements
- A+B may be prior to 10:00; C formed 10:05 accepted, C formed 10:00 or 11:00 excluded. Latest C bar begins 10:50.
- Reject incomplete/mixed-contract patterns or outcomes. C.close mark measured only after bar completion; **no executable entry/fill implied**.
- Valid no-event eligible NY date remains in all per-day denominators with zero selected signal, not removed.
- Missing grid/label days are exclusions with reason, never silent zeros. Enforce exact historical availability and partition membership.
- All event selection, pseudo-control matching and R4 features cannot access any data later than their respective decision time. Donor control outcome is historical, known before case date; prohibit using future dates as donors.
- A first-event selection may not be replaced by the best, largest, winner or the easiest-to-fill gap after day completion.
- R3 first and second rules are online stopping policies; report opportunity-count difference and conditional on days with >=2 events so coverage effects cannot masquerade as better predictive quality.
- Compare fixed-time momentum with complete calendar denominators and signal frequency. **Do not** describe matched pseudo-sides borrowed from FVG cases as an executable baseline or credit simulated returns to them.
- Day-block inference accounts for events nested by date and flags heavy reuse of matched-control donor dates; declare inconclusive if reliable uncertainty cannot be estimated.
- Separate discovery data, chronological validation and an untouched (verified unexposed) holdout; lock holdout manifest **before** computation, restrict metrics/results access, audit unlock. Revisions receive new protocol version and separate genuine holdout.
- R4 forecasts use only pre-09:30 known inputs; previous-day rolling target windows must be lagged and training-only.
- Existing foundation's tests remain intact; add focused synthetic and integration tests. Re-report actual tested count and precisely distinguish earlier 1,375 historical claim from new results.

## Required outputs, authority
Deliver event/eligible-day/control/match and label tables, clearly separated primary and exploratory comparisons, a reproducibility command and hashes, a plain-language null/negative/positive/inconclusive report, source/code diffs and tests, potential specification conflicts, remaining data needs and provider quote/entitlement status.

Implementation may independently decide internal modules, adapters, tests and build sequencing and perform the bounded engineering as authorized by Aide-de-camp. **No purchase, merge, real broker orders, new Trade Plan adoption, trading-authorization changes or performance claims without real data.** Existing PR #116/#117 state and unrelated durable user work must remain protected. If data is unavailable, complete code and synthetic acceptance rather than invent empirical results.

## Known interpretative limit
Primary R1 matching conditions on event vs non-event price patterns and uses event-direction borrowed into historical donor dates. This tests a conditional descriptive difference in outcomes. It is neither randomized treatment nor tradable control. For R3, per-day zero when no event creates an opportunity-frequency effect; always report conditional quality on the both-events subset. Neither R1 nor R3 estimates execution P&L.
