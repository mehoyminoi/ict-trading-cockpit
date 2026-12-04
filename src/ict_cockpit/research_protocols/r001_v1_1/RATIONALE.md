# R001 Statistical Reconciliation — Concise Rationale

**Dispatch 007 | Date 2026-12-03 | Pre-market-outcome amendment to frozen R001 v1.0.**

## Decisions and justification

1. **R3 joint temporal bootstrap accepted conditionally.** Resample date-level paired first/second FVG-policy differences, not independent trades. Overlapping L20 NY-date moving blocks preserve some serial dependence. L5/10/40 sensitivity and year-by-year reporting are mandatory. This does not magically establish stationarity or adequate sample size.

2. **R1 matching uncertainty unresolved by a simple time block.** The matched-case contrast depends on shared historical donor market outcomes. Reused donors, donor dates appearing among cases, and matching with replacement introduce dependence across nonadjacent case dates that a naive moving block bootstrap need not reproduce. The connected-component bootstrap is useful to *diagnose* this structure, but destroying the chronological ordering could lead to different errors. Do not selectively choose whichever CI is more favorable. Nominal R1 significance is withheld **for all v1.1 results** until a future preregistered and independently calibrated joint donor/case estimator is accepted. Shared donor reuse and overlap are additional failure reasons, not the sole barriers. The existing version's cautious suppression is affirmed.

3. **Centered p-value accepted only as approximate.** Compare `|T*−T|` with `|T|`, with plus-one correction. Raw uncentered `|T*|` does not simulate H0. Basic/reverse-percentile interval is more directly aligned with the centered pivot than the previous percentile CI, though this is not a studentized or exact test. Report percentile intervals separately; flag disagreements rather than silently select a favorable summary. Statistical references: Duke PHS701 bootstrap-inference tutorial (centered null tests), Hall/Wilson-type bootstrap-testing critique (null/pivotal statistics), and literature on rolling enrollment matching showing naive rematching bootstraps can fail.

4. **L20 × 20-block proxy revised to necessary, not sufficient.** Twenty complete nonoverlap chunks of length 20 eligible NY dates (N≥400) serve only as a conservative operational screen. Require ≥10 informative nonoverlap chunks, ≥50 nonzero-contribution dates, valid variance, sensible annual support and sensitivity. These thresholds are frozen *methodological conventions*, not a mathematical guarantee of precision or nominal size. If support is insufficient, results remain descriptive/inconclusive. A stable but tiny effect does not become useful merely by passing a p-value threshold.

5. **Volatility-normalized secondary outcome specified, not postponed.** Signed 15-minute ticks divided by median of 12 completed pre-A five-minute true ranges expressed in ticks. Pre-A measurement protects information timing. Donors have their own volatility scales; no global post-event denominator, no lookahead. Secondary only; not another confirmatory opportunity.

6. **Coverage and reuse precommitted.** <80% of first-event dates matched means the R1 matched contrast cannot be generalized to all first-event dates; it can still be described. R1 nominal significance is already withheld by the uncalibrated matching design; donor reuse or case/donor overlap adds explicit dependence warnings. A donor-date concentration >5%, fewer than 50 distinct donors or insufficient effective temporal support also withhold. These conservative thresholds may suppress confirmatory claims; that is preferable to unwarranted precision. They do not turn observational matching into causality.

7. **Holm family preserved.** If one primary test is withheld, the remaining nominal p (if independently valid) is adjusted conservatively for the precommitted two-test family rather than changing the research family after viewing outcomes. Inference eligibility and statistical significance are separate statuses.

8. **No event-definition changes.** R001 v1.0's NYAM FVG boundaries, 15-minute primary label, event clock, online R3 policies, no-event denominators, partitions and holdout policies remain authoritative. R4 remains exploratory. Randomized R3 remains omitted.

## What this does not establish

No actual NQ data were analyzed. The v1.1 test oracle verifies arithmetic and branch conditions on synthetic inputs only. It does not establish bootstrap size, robustness to all financial time-series dependences, or predictive/economic value. Matched FVG association is not causal evidence. Neither the C close nor any forward displacement is a realizable trade fill or net return.

## Integration note

Implementation reported a research foundation with 115 focused and 1,447 total regression tests. That unpublished implementation was not directly available for code-level inspection in this design pass; the normative delta must be mapped to the actual existing owners, not reimplemented as a parallel research engine. Keep the original v1.0 protocol/hashes and untouched holdout exposure record. Data acquisition and QA can proceed independently.
