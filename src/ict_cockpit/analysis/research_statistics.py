"""Deterministic day-block uncertainty; conservative gates never imply trading authority."""
from collections import Counter
import math
import random
import statistics

DRAWS=10000
SEED=20261203
MIN_BLOCKS=20  # conservative implementation gate, not a claimed protocol-specified number


def quantile(xs,q):
    xs=sorted(xs);p=(len(xs)-1)*q;lo=int(p);hi=min(lo+1,len(xs)-1)
    return xs[lo]+(xs[hi]-xs[lo])*(p-lo)


def summarize_bootstrap(observed,draws):
    if not draws:return {'ci95':None,'p_two_sided':None}
    # Center bootstrap around the observed effect for a two-sided null test; plus-one correction.
    p=(1+sum(abs(x-observed)>=abs(observed)-1e-12 for x in draws))/(len(draws)+1)
    return {'ci95':[quantile(draws,.025),quantile(draws,.975)],'p_two_sided':p}


def moving_block(values,length):
    n=len(values);known=[x for x in values if x is not None]
    out={'block_length':length,'draws':DRAWS,'seed':SEED,'eligible_dates':n,'labeled_dates':len(known),
         'effective_blocks_lower_bound':len(known)//length,'ci95':None,'p_two_sided':None}
    if n<length or not known:
        return {**out,'status':'INSUFFICIENT_BLOCKS'}
    total=[0.0];count=[0]
    for x in values:total.append(total[-1]+(x if x is not None else 0));count.append(count[-1]+(x is not None))
    rng=random.Random(SEED);draws=[]
    # Non-circular overlapping moving blocks; paired components already differenced by date.
    for _ in range(DRAWS):
        left=n;s=0.0;c=0
        while left:
            start=rng.randrange(n-length+1);size=min(length,left)
            s+=total[start+size]-total[start];c+=count[start+size]-count[start];left-=size
        if c:draws.append(s/c)
    out.update(summarize_bootstrap(statistics.mean(known),draws))
    out['status']='ESTIMATED' if len(known)//length>=MIN_BLOCKS else 'DESCRIPTIVE_INSUFFICIENT_BLOCKS'
    return out


def dependency_clusters(matches):
    """Preserve all shared donor/case date edges in connected-component resampling."""
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):parent[find(a)]=find(b)
    valid=[m for m in matches if m['contrasts']['15'] is not None]
    for m in valid:
        for d in m['donors']:union(m['case_date'],d['date'])
    clusters={}
    for m in valid:clusters.setdefault(find(m['case_date']),[]).append(m['contrasts']['15'])
    groups=list(clusters.values());n=len(groups)
    out={'method':'connected_case_donor_date_cluster_bootstrap_exploratory','components':n,
         'largest_case_fraction':max(map(len,groups),default=0)/len(valid) if valid else None,
         'ci95':None,'p_two_sided':None}
    if n<2:return out
    rng=random.Random(SEED);sums=[sum(g) for g in groups];counts=list(map(len,groups));draws=[]
    for _ in range(DRAWS):
        selected=[rng.randrange(n) for j in range(n)]
        draws.append(sum(sums[i] for i in selected)/sum(counts[i] for i in selected))
    out.update(summarize_bootstrap(statistics.mean([m['contrasts']['15'] for m in valid]),draws))
    return out


def holm(pvalues):
    """Unknown p-values treated as 1 only for conservative family adjustment; not estimated."""
    order=sorted(pvalues,key=lambda k: pvalues[k] if pvalues[k] is not None else 1)
    result={};running=0
    for i,k in enumerate(order):
        p=pvalues[k]
        running=max(running,min(1,(len(order)-i)*(p if p is not None else 1)))
        result[k]=running if p is not None else None
    return result


def inference(days,matches,partition):
    eligible=[d for d in days if not d['reason']]
    by_date={m['case_date']:m for m in matches}
    r1=[by_date[d['date']]['contrasts']['15'] if d['date'] in by_date else None for d in eligible]
    r3=[d['policies']['15']['first']-d['policies']['15']['second']
        if None not in d['policies']['15'].values() else None for d in eligible]
    counts=Counter(x['date'] for m in matches for x in m['donors'])
    reused={k:v for k,v in counts.items() if v>1}
    primary={name:moving_block(values,20) for name,values in [('R1',r1),('R3',r3)]}
    sensitivity={str(length):{name:moving_block(values,length) for name,values in [('R1',r1),('R3',r3)]} for length in (5,10,40)}
    alternate=dependency_clusters(matches)
    # Fixed case-contrast MBB does not guarantee coverage of shared donor shocks.
    # Preserve the requested estimate; refuse nominal R1 significance where links are reused.
    donor_cases=set(by_date)&set(counts)
    dependence_unresolved=bool(reused or donor_cases)
    ps={k:v['p_two_sided'] if v['status']=='ESTIMATED' else None for k,v in primary.items()}
    if dependence_unresolved:ps['R1']=None
    adjusted=holm(ps)
    return {'primary':primary,'sensitivity_exploratory':sensitivity,
       'donor_uses':dict(sorted(counts.items())),'reused_donors':reused,'donor_also_case_dates':sorted(donor_cases),
       'dependency_alternate':alternate,'R1_dependence_unresolved':dependence_unresolved,
       'holm_two_sided_adjusted':adjusted,'alpha':.05,
       'family_status':'INCONCLUSIVE' if any(x is None for x in ps.values()) else 'COMPUTED_NOT_EDGE_VALIDATION',
       'confirmatory_claim_permitted':False,
       'interpretation':'Development/synthetic or unmatched/dependent/underpowered results cannot establish edge. No automatic promotion.',
       'recipe':'10000 noncircular overlapping paired NY-date block resamples; seed 20261203; percentile CI; centered two-sided plus-one p; Holm family R1/R3.',
       'implementation_choices':{'minimum_effective_blocks':MIN_BLOCKS,'unknown_family_p_for_adjustment_only':1,
                                'reuse_alternate_status':'exploratory; does not replace frozen primary CI'}}
