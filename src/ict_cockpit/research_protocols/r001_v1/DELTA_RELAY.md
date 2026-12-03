# DELTA RELAY — Aide-de-camp Dispatch 005 / R001 Experimental Definition Freeze
**Date:** 2026-12-03. **Origin:** ICT Cockpit Design & Roadmap. **Version:** `ict-r001-experiment-freeze@1.0.0`.

## Objective / status
Converted earlier R001 research charter into normative machine-readable and human-readable R1/R3 definitions with bounded R4. Synthetic independent oracle: **4 unittest methods PASS**; no market data, no empirical edge finding. Current Implementation foundation reportedly has strict canonical OHLCV, immutable hashes, causal/partition-constrained labels, gap handling and recomputation (43 new research tests, 1,375 regression); unpublished implementation source not independently inspected here. Instructions explicitly require integration with existing engine, not replacement.

## Frozen material choices
- Contract-specific unadjusted **NQ**, 5m bars keyed by UTC bar **open**, strict tick grid 0.25 points, NY localized formation times, complete eligible-day coverage 08:45–11:30 ET.
- Three **completed** contiguous bars A/B/C; A/B may precede NYAM; FVG confirmed at **C close** in `[10:05,10:55]` ET. C opening 10:55 finishes at 11:00 and is excluded. Bull `C.low>=A.high+0.25`; bear `C.high<=A.low-0.25`; equality accepted. No minimum displacement or trend filter.
- Mark/reference = `C.close` at formation; signed displacement ticks at exactly +15m primary, +30m secondary, using completed future bar close and strict partitions. **Not a simulated fill or trade return**.
- R1 first FVG of either direction per NY date; matched non-FVG risk-set controls: same exact clock, prior 60 eligible NY dates, no earlier FVG through that time, 12-bar pre-A median true range matched within `|ln(vol_case/vol_control)|<=0.50`, nearest three deterministic donors. Case direction assigned to donor outcomes for **nontradable statistical control**. No match -> unmatched, not zero. Report match coverage and donor reuse.
- Independent calendar-level fixed-clock 10:15 policy: direction = last completed 5m return sign; fixed 10:15 close to 10:30 close; flat days zero. Not described as exact clock exposure matched to variable-time FVG.
- R3 online first vs skip-first/take-second, at most one selected event per eligible NY date, zero signal on no-qualifying-event days; report both calendar-level difference and conditional both-event subset. Full all-event inventory is *descriptive only* due unequal exposure. Randomized `p=.5` online rule with 128 fixed seeds exploratory.
- R4 separately bounded: pre-09:30 Asia/London/overnight range features vs rolling historical/volatility forecast baselines for 10–11 realized range; target loss OOS MAE. Exploratory until adequate overnight data and a separate confirmatory protocol.
- R1 and R3 only primary inferential family: two-sided Holm FWER .05, paired NY-date 20-date moving-block bootstrap 10,000 draws (exploratory block 5/10/40), caveat donor-date reuse can invalidate naive variance; no confirmatory claims if dependable inference unavailable.
- Development 2020–2023, chronological validation 2024–2025 conditional on vendor coverage; holdout separately locked before outcome inspection. Existing 2026 exposure may invalidate claims that all 2026 is pristine: prefer genuinely future-forward or audited untouched periods. Results-driven rule changes -> new version and unused holdout.

## Bias and threat controls
Never select best gap ex post, never infer observation before C closed, never use full-day values as pre-event matching features, never use a later donor date, never cross holes/contract/split/futures-day owner for labels, never recode missing days as zero, never silently drop no-event eligible dates, never call signed displacement P&L. Distinguish statistical matched pseudo-direction from deployable momentum control. Negative, null and inconclusive findings are first-class outcomes.

## Decisions and material uncertainties
**Decided independently:** time-window semantics, earliest/latest C confirmation, one-tick threshold, one-first-event/day, C-close reference, horizons, R3 equal-exposure online policy controls, lagged matching, eligible-day denominator, split governance, primary-vs-exploratory hierarchy and multiplicity family.
**Still material:** actual source coverage and contracts/roll policies; economic-calendar completeness; quality and expense of 5m history; whether donor reuse or low matching coverage makes R1 inference nonidentifiable; source data compatibility and existing engine API; what subset of 2026 or later is truly untouched. None require user approval until paid data, consequential rule dispute, release authorization or risk decision.

## Artifacts and handoff
- `R001_EXPERIMENT_FREEZE_v1.0.json`: authoritative machine protocol.
- `RATIONALE.md`: human-readable estimands/controls, caveats, statistical policy.
- `REFERENCE_CASES.json`, `test_reference_cases.py`: synthetic boundary cases and standalone test oracle (4 PASS).
- `IMPLEMENTATION_HANDOFF.md`: one coherent existing-engine integration package, acceptance gates and exclusions.
- `MANIFEST.sha256`: exact content checksums.

## Next actions / user involvement
Implementation: reconcile protocol with current existing research foundation, implement event/controls/eligible-day/reports in it, run synthetic/integration tests, quote limited historical NQ data where needed, report conflicts and source hashes; no second engine. Research: preserve holdout, audit donor matching and dependence-aware uncertainty before any significance claim. User: no involvement needed for ordinary algorithmic choices; only license/purchase, material discretionary disagreement, model adoption, broker/risk authorization, or consequential change. No trade permissions or capital exposure changes.

**Confidence:** High in mechanical timing/causality definitions and bias-protection direction; moderate in the chosen matching and inference strategy pending real-data sample sizes; unknown in any market predictive advantage or profitability. Negative result is acceptable.
