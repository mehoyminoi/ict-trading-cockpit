# R001 Statistical Reconciliation — Implementation contract
**Dispatch:** Aide-de-camp 007 | **Normative delta:** `ict-r001-statistical-inference@1.1.0` over immutable `ict-r001-experiment-freeze@1.0.0` | **Status:** PRE-RESULTS specification | **No real market observations evaluated**

## Decision table

| Issue | Decision |
|---|---|
| Paired NY-date moving-block bootstrap | RETAIN for R3 as the primary temporal estimator; case-level contrasts must be computed before resampling, preserving zero-event dates. For R1 retain as descriptive/conditional diagnostic, not automatically valid inference under matching with replacement. |
| Shared donor / case-donor overlap | Treat as graph-linked dependence. R1 nominal confirmatory inference is **withheld throughout v1.1** because the frozen matching-with-reuse design has no validated joint donor/case sampling distribution. Any repeated donor NY date or donor date overlapping a case date is an additional explicit dependence failure (whether or not bar times differ); insufficient coverage, concentrated controls or inadequate blocks are separate failures. No observed result can unlock R1; that requires a new pre-result calibrated inference protocol. The connected-component bootstrap remains a sensitivity diagnostic only; it does not reinstate confirmatory p-values. |
| Centered bootstrap p | CONDITIONAL ACCEPTANCE: use the centered empirical distribution of each pre-registered statistic (not raw bootstrap statistics), with two-sided plus-one tails. This is an asymptotic approximation; it is NOT an exact randomization p, especially under matching selection and low effective blocks. Use basic/reverse-percentile interval for decision consistency; keep percentile CI only as sensitivity/display, clearly identified. |
| L20 sufficiency | Treat 20 complete non-overlapping chunks as **necessary screening proxy, not sufficient independence or precision**. Require informative support and a nondegenerate bootstrap; tests on sparse data return DESCRIPTIVE_INCONCLUSIVE, never a p-value claim. |
| Volatility outcome | Define 15m secondary signed displacement divided by pre-event median 5m true range in ticks, calculated strictly before candle A (and before the corresponding pseudo-A for each donor); no realized future scale. Details below. |
| Match coverage / reuse | Full denominator and match diagnostic required. <80% matched first-event dates => R1 exploratory matched-subset finding only; cannot generalize to all first-event days. Any donor reuse/case overlap disables R1 nominal inference regardless of coverage. |
| Versioning | Additive v1.1 inference amendment ONLY. All v1.0 event timestamps, gaps, controls, source QA, splits, and original outcomes remain unchanged. Save v1.0 alongside this delta; do not retroactively rewrite its hash. |

## 1. Statistical objects and equations

Let `d=1..N` index chronologically ordered **eligible NY calendar dates** in the relevant fixed partition. Keep a zero record for a policy that finds no FVG. Missing/QA-excluded dates are separately logged, not assigned zeros. For a policy selected event `e_d` of direction `s ∈ {+1,-1}` and completed-bar C close `P0`, define

`Y_d(h) = s * (Close_at_exact_horizon(P0,h) - P0) / 0.25`, with `h=15m` primary, `h=30m` exploratory. Both price terms must belong to the selected contract and appropriate time/partition as in v1.0; C-close is **not a fill**.

R3: `Z_d = I(first exists)*Y_first,d(15) - I(second exists)*Y_second,d(15)`. `theta_R3=mean_{all eligible d}(Z_d)`. Missing required 15m horizon is NOT converted to zero; excludes that day from that metric with reason, and coverage is reported. The conditional target population for that metric is documented. Retain a separate unconditional eligibility/coverage table.

R1: For each first-event case `i` with `m_i` matched donor dates selected by **frozen** v1.0 matching, define `D_i = Y_case,i(15) - (1/m_i)*sum_{j=1..m_i} Y_donor(i,j; case_side,15)`. `theta_R1=mean_{i in matched cases} D_i`. Unmatched cases are NOT zero and never included in the matched-case denominator. A donor's pseudo-side is borrowed from its case only for a statistical comparison; not a tradable signal.

The source matching ledger must retain donor **date**, exact pseudo-event time, pseudo-side, case date, observation availability, reuse count and case/donor role. Define donor-date reuse across distinct cases regardless of pseudo-time or side, and case/donor overlap when any NY date plays both roles in the matched analysis. Report both **date-level** and **event-level** overlap counts. Distinct cases and donors may be joined through shared donor dates; connected-component diagnostic resamples components, not individual pairs.

### Volatility-normalized secondary

For any event or donor pseudo-event, define `A_open = C_open - 10 min` (per v1.0). Compute true range in points on each of the **12 completed 5m bars immediately before A_open**:

`TR_t = max(H_t - L_t, abs(H_t - C_{t-1}), abs(L_t - C_{t-1}))`.

`V = median(TR_{t-11},...,TR_t) / 0.25`, with final TR bar ending exactly at `A_open`. Last reference prior close must already be available. `V` must be finite, >0, and based only on the same pre-A information; no post-A price information in the denominator. Use fractional ticks without intermediate rounding. `Y_norm = Y(15) / V` (dimensionless). If `V<=0`, input incomplete, or no pre-A close, this secondary value is MISSING_WITH_REASON, not zero; no change to primary cohort or matching. R1 secondary difference `D_norm,i = Y_norm,case - mean(Y_norm,donors)`; R3 secondary per-date difference with 0 for genuine no-event policy and missingness handling identical to primary. Do **not** simply divide a matched excess by the case's volatility. Fixed-time comparisons use their own prospective 12-bar pre-reference volatility and retain separate exposure semantics.

The v1.0 R1 matching volatility feature already uses these 12 pre-A completed TRs. Reuse its numerically verified source rather than recomputing from future bars. This outcome is exploratory; no new familywise claim.

## 2. Bootstrap algorithm and test

For R3 (and R1 descriptive diagnostic), construct a chronological sequence on the **full eligible NY-date index within a single partition**, retaining zero-signal eligible dates and marked excluded dates separately. For R1 attach each matched-case contrast to its original case date, and mark all other eligible dates as NO_MATCH rather than zero contrast. For each bootstrap replicate, compute the ratio `sum(resampled matched-case contrasts)/number(resampled matched cases)`; a replicate with zero matched cases is nonestimable. Do not collapse R1 to consecutive matched-case dates or average zeros for unmatched dates. R1 donor-market outcomes stay fixed under this diagnostic, so its uncertainty is conditional on the frozen matched ledger, not full joint donor uncertainty. If an eligible date is missing a label, it must not silently become zero. Either mark the metric's nonestimable coverage and use the strictly documented complete-case target subset, or stop inference if its missingness threatens interpretability. Preserve gaps as boundaries; **never resample a block across an ineligible/missing/exchange-closed day or split boundary**. If this leaves too few length-L contiguous eligible-date blocks, mark the metric inconclusive. A regular closure between eligible trading dates does not interrupt the eligible-date index; an unexpected data-quality exclusion DOES break the run.

At L=20 eligible dates, sample overlapping contiguous blocks of L with replacement, concatenate until N entries and truncate to N. Preserve the within-day paired R3 values; never independently bootstrap first and second policy. Repeat B=10,000, seed=20261203. Report L=5/10/40 exploratory sensitivity (same original data, deterministic separate generator streams). Compute `T=mean(Z_d)` and `T_b*` for every bootstrap replicate.

For nondegenerate valid draws and null H0:T=0, centered two-sided p-value:

`p = (1 + sum_b 1[ abs(T_b* - T) >= abs(T) ]) / (B + 1)`.

This is **approximate centered bootstrap null inference**, not an exact finite-sample test. Rounding and floating-point tie comparisons should be deterministic; equality counts as extreme. Never use `(1+count(|T_b*|>=|T|))/(B+1)` (raw uncentered statistic). Apply Holm for the two primary R1/R3 claims only **when BOTH are independently eligible**; if R1 is withheld, preserve the predeclared two-hypothesis family and conservatively multiply the R3 nominal p by 2 (cap at 1); do not shrink the family post hoc. When R3 is ineligible, likewise no nominal R3 significance. A missing test is never coded as p=1 silently; output `status=withheld` and `family_adjustment_policy` explicitly.

`CI_basic = [2*T - quantile(T_b*, 0.975), 2*T - quantile(T_b*, 0.025)]`. For reference, report `CI_percentile=[q_0.025(T_b*),q_0.975(T_b*)]` as an exploratory sensitivity interval, not as the governing CI. Percentile and centered-test decisions can differ under skew; prevent automatic promotion if basic CI and centered p inference disagree on zero exclusion / alpha (report `INFERENCE_DISCORDANCE`). Neither is a guarantee of valid coverage without sufficient temporal/dependence support.

Holm two-sided family-wise alpha=0.05. If two tests become eligible under a **future preregistered** inference revision, apply the ordinary two-test Holm stepdown: sorted p_(1)<=p_(2), adjusted p_(1)=min(1,2*p_(1)), adjusted p_(2)=min(1,max(2*p_(1),p_(2))). Under v1.1 R1 is always nominally withheld; the eligible R3 p (if valid) is multiplied by 2 and the R1 test remains WITHHELD, not assigned p=1.

## 3. Decision gates (sufficiency and representation)

- **TEMPORAL SUPPORT REQUIRED** for either nominal inference: at least `sum_over_contiguous_QA_clean_runs floor(run_length/L)>=20` non-overlapping L20 chunks of complete eligible-date observations, at least 10 of those chunks containing a nonzero contribution for the hypothesis, and at least 50 dates with nonzero contributions. For R1, also require at least 50 matched-case dates with identifiable labels; matched-case contrasts equal to zero still contribute sample support but do not count toward informative-day support. These are conservative screening conventions, not statistical proofs; also require finite, nonzero bootstrap variability and meaningful per-year support. Report each count. Count based on original data, **not the number of bootstrap draws or the count of overlapping windows**.
- **R1 additional diagnostics:** >=80% of otherwise eligible first-event dates matchable with label available; >=50 distinct donor NY dates; no single donor date >5% of donor-case memberships; audit **donor-date reuse across distinct cases** and **case/donor NY-date overlap**. Failure of any criterion adds a specific withholding reason; passing all does **not** lift v1.1’s blanket `WITHHELD_UNCALIBRATED_MATCHING_INFERENCE` status. Report descriptive matched contrast and selection/coverage diagnostics. Calibrating inference for this frozen matching procedure requires a future pre-result statistical specification, not choosing a favorable estimator after seeing outcomes.
- **R3 gate:** each policy must be computed online from unchanged v1.0 event rules; per-date difference and zero-event statuses preserved. No comparable nominal inference if required labels fail coverage checks. If insufficient event density/temporal support, descriptive only.
- **R1 donor-graph diagnostic:** for shared-donor/overlap cases, emit connected components over case/donor NY dates and report number, largest size, largest case fraction and donor effective count `N_eff=(sum k_j)^2/sum(k_j^2)` for donor usage counts k_j. The component bootstrap is **exploratory only** and may be unusable if a giant component dominates or chronological dependence is destroyed. It must never replace the withheld primary nominal test or be used to select a favorable inference method after viewing outcomes.
- **Coverage:** less than 80% first-event match coverage => representativeness limitation; report covariate and calendar differences of matched vs unmatched first-event dates using only pre-event data. No claims about the full eligible-event population. >=80% coverage alone cannot prove absence of selection bias.
- **Sensitivity:** L5/L10/L40 results reported whether significant or not. Divergent sign, very unstable intervals, or weak year-by-year support → `FRAGILE`; no advancement based solely on L20.
- **Eligible-day denominators:** report all eligible dates, QA exclusions, no-event days, first events, second events, matched cases, unmatched cases, missing labels and exposure rates. Non-event = zero only for no-signal policy measures, not for matched contrasts or missing data.
- **Claims:** R1 is a matched, observational incremental association; it is not randomized causal treatment assignment. R3 concerns signal-policy selection and signed-price movement, not net trading returns. Neither establishes executable expectancy.

**Advance:** only after independent period/holdout evaluation shows practically meaningful, directionally stable effects versus baselines with valid gating and multiplicity treatment; that advances to **execution-mechanics research**, not deployment. **Revise:** data QA, coverage, dependence, discordance, high sensitivity, or measurement ambiguity. **Retire/deprioritize:** robust null/negative evidence or repeated inability to obtain identifiable, interpretable comparisons. If inference remains withheld, status is **INCONCLUSIVE**, never null evidence.

## 4. Scope/implementation boundaries

- Integrate v1.1 into existing unpublished research engine. Read its actual current owners and reconcile naming and bootstrap implementation; no parallel engine. Preserve v1.0 manifest and SHA/hash alongside additive amendment; evidence/report records both hashes.
- Existing source QA, chronological partitioning and prospective feature restrictions stay authoritative. No holdout exposure for QA acceptance other than preregistered source-integrity checks. Do not calibrate thresholds on market outcomes.
- R4 remains exploratory; v1.0 pre-09:30 features, warmup, no-leakage conventions and baseline policies unchanged. Optional randomized R3 variant remains omitted.
- Do not introduce an additional donor dependence estimator as confirmatory by convenience. Proper shared-donor-aware inference would require separately specified validation/calibration before promotion of R1 with overlap.
- No broker/execution integration, financial return claims, new ICT discretionary criteria, schema migrations or capital authorization.
- Focused tests and deterministic seed/recompute outputs; user need not perform another large operator smoke campaign for a pure research-statistics reconciliation.

## 5. Acceptance cases (normative)

Use `STAT_ACCEPTANCE_CASES.json` and `test_stat_oracle.py`. Expected assertions:

1. R3 zero/no-event days stay in the 15m per-day denominator; QA missing days do not silently become zero.
2. FVG 15m signed-tick example and bearish sign; normalized formula uses 12 completed pre-A TR values only.
3. R1 normalized contrast divides each case and donor by its own prospective V, not a shared post-event scale.
4. Any reused donor **date** across distinct cases disables nominal R1 inference even when donor pseudo-times differ.
5. A date used as case and donor likewise disables R1 nominal significance.
6. A single giant donor component makes connected-component inference diagnostic/inconclusive.
7. L20 sample with N=399 eligible dates fails 20-block proxy; N=400 in a single QA-clean run passes the size proxy but only if informative-support and other gates also pass. Fragmented runs must be evaluated with the sum of their separate floor(run_length/20) counts.
8. All-zero R3 per-date contrasts cannot yield a nominal p-value despite N>=400.
9. `T=2.0`, bootstrap replicates `[1.0,1.5,2.5,3.0]` give centered p=0.2, whereas *raw* uncentered p=0.6; explicitly test against this mistake. (B=4 mini-fixture only; production B=10,000.)
10. With one eligible p=0.012 and a withheld second primary claim, adjusted p=0.024 under fixed two-test family; absent test remains `WITHHELD`, not p=1.
11. Percentile/basic CI behavior and decision discordance are surfaced, not silently reconciled.
12. No market-data values or trial result claims are inserted into source artifacts.

## 6. Reporting schema (minimum)

`{protocol_base_id,protocol_base_sha,stat_delta_id,stat_delta_sha,data_manifest_sha,code_sha,partition_id,metric_id,estimand,population_n,eligible_day_n,non_event_n,first_event_n,second_event_n,labeled_n,matched_n,unmatched_n,match_coverage,donor_unique_dates,donor_reuse_dates,donor_overlap_dates,donor_ess,largest_graph_component_fraction,block_L,nonoverlap_block_count,informative_block_count,informative_day_count,bootstrap_B,seed,estimate,CI_basic,CI_percentile,p_nominal_or_null,p_Holm_or_null,primary_claim_status,withheld_reasons,yearwise,sensitivity_L5_L10_L40,exclusion_ledger}`.

**Required output statuses:** `WITHHELD_UNCALIBRATED_MATCHING_INFERENCE`, `DESCRIPTIVE_INCONCLUSIVE`, `WITHHELD_DEPENDENCE`, `WITHHELD_COVERAGE`, `WITHHELD_SUPPORT`, `INFERENCE_DISCORDANCE`, `EXPLORATORY_ONLY`, `ELIGIBLE_FOR_CONFIRMATORY_INTERPRETATION`. This last label does *not* imply a significant result, a causal effect, profitability, or advancement.
