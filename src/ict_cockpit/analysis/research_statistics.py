"""Frozen additive R001 v1.1 statistics. R1 confirmation is always withheld."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import statistics

DRAWS = 10000
SEED = 20261203
MIN_BLOCKS = 20
DELTA_DIR = Path(__file__).resolve().parents[1] / 'research_protocols/r001_v1_1'
DELTA_HASH = 'c8d97151f70ce265d2acd75835b4e49e74b14f10a22d8978eea0574add7cbd80'
R1_STATUS = 'WITHHELD_UNCALIBRATED_MATCHING_INFERENCE'


def delta():
    raw = (DELTA_DIR / 'R001_STATISTICAL_DELTA_v1.1.json').read_bytes()
    if sha256(raw).hexdigest() != DELTA_HASH:
        raise ValueError('Frozen statistical delta checksum mismatch')
    return json.loads(raw)


def stream_seed(metric, length):
    # Stable independent streams, no dependence on Python's randomized hash().
    return int.from_bytes(sha256(f'{SEED}:{metric}:{length}'.encode()).digest()[:8], 'big')


def quantile(xs, q):
    xs = sorted(xs)
    p = (len(xs)-1)*q
    lo = int(p)
    hi = min(lo+1, len(xs)-1)
    return xs[lo]+(xs[hi]-xs[lo])*(p-lo)


def inference_discordant(p, lo, hi, alpha=.05):
    return (p <= alpha) != (lo > 0 or hi < 0)


def summarize_bootstrap(observed, draws):
    if not draws:
        return {'ci95': None, 'CI_basic': None, 'CI_percentile': None, 'p_two_sided': None,
                'discordance': False, 'nonzero_variability': False}
    if not math.isfinite(observed) or not all(math.isfinite(v) for v in draws):
        raise ValueError('Nonfinite bootstrap statistic')
    low, high = quantile(draws, .025), quantile(draws, .975)
    basic = [2*observed-high, 2*observed-low]
    p = (1+sum(abs(x-observed) >= abs(observed) for x in draws))/(len(draws)+1)
    return {'ci95': basic, 'CI_basic': basic, 'CI_percentile': [low, high],
            'p_two_sided': p, 'discordance': inference_discordant(p, *basic),
            'nonzero_variability': max(draws) > min(draws)}


def support_counts(runs, length=20):
    chunks = [run[i:i+length] for run in runs for i in range(0, len(run)-length+1, length)]
    return {'nonoverlap_block_count': len(chunks),
            'informative_block_count': sum(any(x is not None and x != 0 for x in c) for c in chunks),
            'informative_day_count': sum(x is not None and x != 0 for r in runs for x in r),
            'labeled_n': sum(x is not None for r in runs for x in r)}


def support_gate(counts):
    return (counts['nonoverlap_block_count'] >= 20 and
            counts['informative_block_count'] >= 10 and counts['informative_day_count'] >= 50)


def moving_block(values, length, *, runs=None, metric='R3'):
    """Blocks never straddle a QA gap; regular closures are removed by metric_runs."""
    runs = [values] if runs is None else runs
    if [v for run in runs for v in run] != list(values):
        raise ValueError('Run index differs from metric sequence')
    if any(v is not None and not math.isfinite(v) for v in values):
        raise ValueError('Nonfinite metric input')
    known = [v for v in values if v is not None]
    n = len(values)
    counts = support_counts(runs, 20)  # sufficiency always uses frozen L20, not sensitivity L
    out = {'block_length': length, 'draws': DRAWS, 'seed': SEED,
           'stream_seed': stream_seed(metric, length), 'eligible_dates': n,
           'labeled_dates': len(known), 'run_lengths': list(map(len, runs)), **counts,
           'estimate': statistics.mean(known) if known else None,
           'ci95': None, 'CI_basic': None, 'CI_percentile': None, 'p_two_sided': None,
           'nonestimable_draws': 0, 'discordance': False, 'nonzero_variability': False,
           'status': 'DESCRIPTIVE_INCONCLUSIVE', 'withheld_reasons': []}
    # Prefix tables make block sums O(1), retaining null NO_MATCH dates for R1.
    blocks = []
    for run in runs:
        sums, nums = [0.0], [0]
        for v in run:
            sums.append(sums[-1]+(v if v is not None else 0))
            nums.append(nums[-1]+(v is not None))
        blocks.extend((sums, nums, i) for i in range(len(run)-length+1))
    if not known or not blocks:
        out['withheld_reasons'] = ['WITHHELD_SUPPORT:no_estimable_length_L_blocks']
        return out
    rng = random.Random(out['stream_seed'])
    draws = []
    for _ in range(DRAWS):
        left, total, count = n, 0.0, 0
        while left:
            sums, nums, i = blocks[rng.randrange(len(blocks))]
            size = min(length, left)
            total += sums[i+size]-sums[i]
            count += nums[i+size]-nums[i]
            left -= size
        if count:
            draws.append(total/count)
    out.update(summarize_bootstrap(out['estimate'], draws))
    out['nonestimable_draws'] = DRAWS-len(draws)
    reasons = []
    if not support_gate(counts): reasons.append('WITHHELD_SUPPORT:chunks_or_informative_dates')
    if any(len(run) < length for run in runs):
        reasons.append('WITHHELD_SUPPORT:short_run_not_represented_in_resampling')
    if metric == 'R1' and len(known) < 50: reasons.append('WITHHELD_SUPPORT:matched_labels_below_50')
    if not out['nonzero_variability']: reasons.append('WITHHELD_SUPPORT:zero_bootstrap_variability')
    if out['nonestimable_draws']: reasons.append('WITHHELD_SUPPORT:nonestimable_replicates')
    if out['discordance']: reasons.append('INFERENCE_DISCORDANCE')
    out['withheld_reasons'] = reasons
    out['status'] = ('INFERENCE_DISCORDANCE' if out['discordance'] else
                     'DESCRIPTIVE_INCONCLUSIVE' if reasons else 'ELIGIBLE_FOR_CONFIRMATORY_INTERPRETATION')
    # Diagnostic p may be retained; inference() alone assigns nominal p after ALL gates.
    return out


def dependency_clusters(matches):
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b): parent[find(a)] = find(b)
    valid = [m for m in matches if m['contrasts']['15'] is not None]
    for m in valid:
        find(m['case_date'])
        for donor in m['donors']: union(m['case_date'], donor['date'])
    nodes = {}
    for node in list(parent): nodes.setdefault(find(node), []).append(node)
    groups = {}
    for m in valid: groups.setdefault(find(m['case_date']), []).append(m['contrasts']['15'])
    groups = list(groups.values())
    out = {'method': 'connected_case_donor_date_cluster_bootstrap_exploratory',
           'components': len(groups), 'largest_node_count': max(map(len, nodes.values()), default=0),
           'largest_case_fraction': max(map(len, groups), default=0)/len(valid) if valid else None,
           'ci95': None, 'p_two_sided': None, 'status': 'EXPLORATORY_ONLY'}
    if len(groups) < 2:
        out['limitation'] = 'insufficient_components'
        return out
    rng = random.Random(stream_seed('R1-components', 0))
    sums, counts = list(map(sum, groups)), list(map(len, groups))
    draws = []
    for _ in range(DRAWS):
        ix = [rng.randrange(len(groups)) for _ in groups]
        draws.append(sum(sums[i] for i in ix)/sum(counts[i] for i in ix))
    out.update(summarize_bootstrap(statistics.mean([m['contrasts']['15'] for m in valid]), draws))
    out['limitation'] = 'Conditional graph diagnostic destroys chronology; never promotes R1'
    return out


def holm(pvalues):
    eligible = {k: p for k, p in pvalues.items() if p is not None}
    out = {k: None for k in pvalues}
    if len(eligible) == 1:
        k, p = next(iter(eligible.items())); out[k] = min(1, 2*p)
    elif len(eligible) == 2:
        running = 0
        for i, (k, p) in enumerate(sorted(eligible.items(), key=lambda kv: kv[1])):
            running = max(running, min(1, (2-i)*p)); out[k] = running
    return out


def metric_runs(days, matches, metric):
    by_date = {m['case_date']: m for m in matches}
    runs, run, missing = [], [], []
    for day in days:
        if day['reason'] == 'exchange_closed': continue
        if day['reason']:
            if run: runs.append(run); run = []
            continue
        if metric == 'R1':
            m = by_date.get(day['date'])
            value = m['contrasts']['15'] if m else None
            # NO_MATCH keeps its eligible index; missing labels on a matched case break it.
            bad = m is not None and m['status'] == 'matched' and value is None
        else:
            p = day['policies']['15']; bad = None in (p['first'], p['second'])
            value = None if bad else p['first']-p['second']
        if bad:
            missing.append(day['date'])
            if run: runs.append(run); run = []
        else: run.append(value)
    if run: runs.append(run)
    return runs, missing


def donor_diagnostics(matches, first_event_n, events=()):
    uses = Counter(d for m in matches for d in {x['date'] for x in m['donors']})
    cases = {m['case_date'] for m in matches if m['donors']}
    overlaps = sorted(cases & uses.keys())
    reused = {d: n for d, n in sorted(uses.items()) if n > 1}
    labeled = sum(m['contrasts']['15'] is not None for m in matches)
    total = sum(uses.values())
    case_times = {(e['date'], e['time']) for e in events if any(m['case_id'] == e['id'] for m in matches)}
    event_overlap = sum((d['date'], d.get('pseudo_time')) in case_times for m in matches for d in m['donors']) if events else None
    return {'match_coverage': labeled/first_event_n if first_event_n else None,
            'matched_labeled_n': labeled, 'donor_unique_dates': len(uses),
            'donor_uses': dict(sorted(uses.items())), 'reused_donors': reused,
            'donor_also_case_dates': overlaps, 'date_overlap_count': len(overlaps),
            'event_overlap_memberships': event_overlap,
            'event_overlap_basis': 'exact NY date and completion timestamp; date overlap counted separately',
            'max_donor_membership_fraction': max(uses.values(), default=0)/total if total else None,
            'donor_ess': total*total/sum(n*n for n in uses.values()) if total else 0}


def inference(days, matches, partition, events=()):
    delta()
    primary, sensitivity, nominal = {}, {}, {'R1': None, 'R3': None}
    missing_by_metric = {}
    for metric in ('R1', 'R3'):
        runs, missing = metric_runs(days, matches, metric)
        values = [v for run in runs for v in run]
        primary[metric] = moving_block(values, 20, runs=runs, metric=metric)
        missing_by_metric[metric] = missing
        if missing:
            primary[metric]['withheld_reasons'].append('WITHHELD_COVERAGE:missing_labels')
            primary[metric]['status'] = 'DESCRIPTIVE_INCONCLUSIVE'
        for length in (5, 10, 40):
            sensitivity.setdefault(str(length), {})[metric] = moving_block(values, length, runs=runs, metric=metric)
    valid = [d for d in days if not d['reason']]
    diag = donor_diagnostics(matches, sum(bool(d['first']) and d['policies']['15']['first'] is not None for d in valid), events)
    reasons = [R1_STATUS, *primary['R1']['withheld_reasons']]
    if diag['match_coverage'] is None or diag['match_coverage'] < .8:
        reasons.append('WITHHELD_COVERAGE:matched_subset_below_80_percent')
    if diag['donor_unique_dates'] < 50: reasons.append('WITHHELD_SUPPORT:unique_donors_below_50')
    if diag['max_donor_membership_fraction'] is None or diag['max_donor_membership_fraction'] > .05:
        reasons.append('WITHHELD_DEPENDENCE:donor_concentration')
    if diag['reused_donors']: reasons.append('WITHHELD_DEPENDENCE:donor_date_reuse')
    if diag['donor_also_case_dates']: reasons.append('WITHHELD_DEPENDENCE:case_donor_overlap')
    primary['R1'].update(status=R1_STATUS, withheld_reasons=reasons)
    if primary['R3']['status'] == 'ELIGIBLE_FOR_CONFIRMATORY_INTERPRETATION':
        nominal['R3'] = primary['R3']['p_two_sided']
    annual_support = {}
    for year in sorted({d['date'][:4] for d in days}):
        yr = [d for d in days if d['date'][:4] == year]
        runs, _ = metric_runs(yr, matches, 'R3')
        annual_support[year] = support_counts(runs)
    # No invented quantitative 'stability' threshold: publish intervals and require review.
    fragile = any(c['informative_day_count'] == 0 or c['nonoverlap_block_count'] == 0 for c in annual_support.values())
    signs = {v['CI_basic'][0] > 0 or v['CI_basic'][1] < 0
             for v in [primary['R3'], *(s['R3'] for s in sensitivity.values())] if v['CI_basic']}
    if fragile:
        primary['R3']['withheld_reasons'].append('WITHHELD_SUPPORT:annual_support_absent_or_no_complete_chunk')
        primary['R3']['status'] = 'DESCRIPTIVE_INCONCLUSIVE'
        nominal['R3'] = None
    fragile |= len(signs) > 1
    for k in primary: primary[k]['p_nominal_or_null'] = nominal[k]
    return {'stat_delta_id': delta()['schema_id']+'@1.1.0', 'stat_delta_sha': DELTA_HASH,
            'partition_id': partition, 'primary': primary, 'sensitivity_exploratory': sensitivity,
            **diag, 'dependency_alternate': dependency_clusters(matches),
            'R1_dependence_unresolved': bool(diag['reused_donors'] or diag['donor_also_case_dates']),
            'missing_label_dates': missing_by_metric, 'annual_support': annual_support,
            'robustness_status': 'FRAGILE' if fragile else 'REQUIRES_ANNUAL_AND_SENSITIVITY_REVIEW',
            'holm_two_sided_adjusted': holm(nominal), 'alpha': .05,
            'family_adjustment_policy': 'Fixed family size 2; R1 withheld/null; eligible R3 min(1,2p)',
            'family_status': 'R1_WITHHELD_R3_ELIGIBLE' if nominal['R3'] is not None else 'INCONCLUSIVE',
            'confirmatory_claim_permitted': False,
            'recipe': 'Paired QA-clean NY-date runs; overlapping blocks; concatenate/truncate; basic CI; centered inclusive plus-one p. Separate SHA256-derived streams from seed 20261203.',
            'limits': ['R1 withheld regardless of diagnostics.', 'Chunk counts are screening proxies, not formal effective sample size.',
                       'R3 eligibility is not significance, edge, independent holdout validation or automatic advancement.']}
