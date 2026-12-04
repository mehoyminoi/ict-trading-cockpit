"""Independent synthetic arithmetic acceptance oracle; NOT a market inference implementation."""
from collections import Counter
from math import floor, isfinite
from statistics import median, mean

def centered_p(t,boots):
    if not boots: raise ValueError('empty bootstrap')
    return (1+sum(abs(x-t)>=abs(t) for x in boots))/(len(boots)+1)

def quantile_linear(values,q):
    s=sorted(values)
    h=(len(s)-1)*q
    lo=floor(h)
    return s[lo] + (s[min(lo+1,len(s)-1)]-s[lo])*(h-lo)

def basic_ci(t,boots):
    return [2*t-quantile_linear(boots,.975),2*t-quantile_linear(boots,.025)]

def vol_norm(y,tr):
    if len(tr)!=12: return None
    v=median(tr)
    if not isfinite(v) or v<=0: return None
    return y/v

def dep_flags(cases):
    counts=Counter(d for c in cases for d in set(c['donors']))
    case_dates={c['case'] for c in cases}
    return any(n>1 for n in counts.values()), bool(case_dates & counts.keys())

def support(n,inf_chunks,inf_days,L=20):
    return n//L>=20 and inf_chunks>=10 and inf_days>=50

def holm_one(p): return min(1,2*p)
def holm_two(ps):
    ix=sorted(range(2),key=lambda i:ps[i]); out=[0.,0.]
    out[ix[0]]=min(1,2*ps[ix[0]])
    out[ix[1]]=min(1,max(out[ix[0]],ps[ix[1]]))
    return out

def r3_day_mean(z): return mean(z)


def donor_component_diagnostics(cases):
    """Undirected date graph; reports largest fraction of *case* dates in one component."""
    graph={}
    case_dates={c['case'] for c in cases}
    for c in cases:
        graph.setdefault(c['case'],set())
        for donor in c['donors']:
            graph.setdefault(donor,set()).add(c['case'])
            graph[c['case']].add(donor)
    visited=set(); components=[]
    for v in graph:
        if v in visited:continue
        todo=[v]; group=set()
        while todo:
            node=todo.pop()
            if node in group:continue
            group.add(node);todo.extend(graph[node]-group)
        visited |= group;components.append(group)
    return {'components':len(components),
            'largest_case_fraction':max((len(g & case_dates)/len(case_dates) for g in components),default=0.)}

def inference_discordant(p,lo,hi,alpha=.05):
    return (p<=alpha) != (lo>0 or hi<0)
