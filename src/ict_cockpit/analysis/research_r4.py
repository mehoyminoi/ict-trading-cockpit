"""Bounded exploratory R4; same immutable inputs, chronological training only."""
from datetime import date,timedelta
import statistics
import math
from ict_cockpit.analysis import research_r001 as x, research_fvg as f


def solve(a,b):
    a=[list(row)+[v] for row,v in zip(a,b)];n=len(b)
    for j in range(n):
        pivot=max(range(j,n),key=lambda k:abs(a[k][j]))
        a[j],a[pivot]=a[pivot],a[j]
        if abs(a[j][j])<1e-12:raise ValueError('Singular model')
        divisor=a[j][j];a[j]=[v/divisor for v in a[j]]
        for k in range(n):
            if k!=j:
                v=a[k][j];a[k]=[u-v*w for u,w in zip(a[k],a[j])]
    return [row[-1] for row in a]


def predict(train,current):
    xs=[r['features'] for r in train];ys=[r['target_points'] for r in train]
    means=[statistics.mean(col) for col in zip(*xs)]
    scales=[statistics.pstdev(col) or 1 for col in zip(*xs)]
    z=[[1]+[(v-m)/s for v,m,s in zip(row,means,scales)] for row in xs]
    a=[[sum(row[i]*row[j] for row in z)+(10 if i==j and i else 0) for j in range(5)] for i in range(5)]
    b=[sum(row[i]*y for row,y in zip(z,ys)) for i in range(5)]
    coef=solve(a,b);now=[1]+[(v-m)/s for v,m,s in zip(current,means,scales)]
    ridge=sum(v*c for v,c in zip(now,coef))
    v=[row[3] for row in xs];vm=statistics.mean(v);ym=statistics.mean(ys)
    denominator=sum((t-vm)**2 for t in v)
    beta=sum((t-vm)*(y-ym) for t,y in zip(v,ys))/denominator if denominator else 0
    return {'ridge_alpha10':ridge,'prior20_median':statistics.median(ys[-20:]),
            'realized_range_ols':ym+beta*(current[3]-vm)}, {'means':means,'scales':scales,'coefficients':coef}


def evaluate(inputs,manifest):
    _,indexed,days,source_hash=x.prepare(inputs,manifest);x.require_unlocked(manifest,source_hash)
    rows=[];train=[]
    for day in days:
        record={'date':day['date'],'partition':day['partition'],'status':day['reason'] or 'pending'};rows.append(record)
        if day['reason']:continue
        d=date.fromisoformat(day['date']);bars=indexed[day['dataset_id']]
        intervals=[(f.local(d-timedelta(days=1),'18:00'),f.local(d,'00:00')),
                   (f.local(d,'00:00'),f.local(d,'06:00')),
                   (f.local(d-timedelta(days=1),'18:00'),f.local(d,'09:30')),
                   (f.local(d,'08:30'),f.local(d,'09:30')),
                   (f.local(d,'10:00'),f.local(d,'11:00'))]
        ranges=[]
        for a,b in intervals:
            seq=[bars.get(a+i*x.FIVE) for i in range(int((b-a)/x.FIVE))]
            ranges.append(None if any(v is None for v in seq) else float(max(v.high for v in seq)-min(v.low for v in seq)))
        if None in ranges:record['status']='incomplete_overnight_or_target';continue
        record.update(features=ranges[:4],target_points=ranges[4],forecast_cutoff=f.local(d,'09:30').isoformat(),
                      training_dates=[t['date'] for t in train],status='warmup')
        if len(train)>=20:
            prediction,model=predict(train,record['features'])
            record.update(status='predicted_exploratory',predictions=prediction,training_model=model,
                          absolute_errors={k:abs(v-record['target_points']) for k,v in prediction.items()})
        train.append(record)
    predictions=[r for r in rows if r['status']=='predicted_exploratory']
    return {'protocol_sha256':x.PROTOCOL_HASH,'source_hash':source_hash,'rows':rows,
       'minimum_training_dates':20,'status':'EXPLORATORY_NOT_CONFIRMATORY',
       'missing_overnight_dates':sum(r['status']=='incomplete_overnight_or_target' for r in rows),
       'mae_by_partition':{p:{k:statistics.mean(r['absolute_errors'][k] for r in predictions if r['partition']==p)
            for k in ('ridge_alpha10','prior20_median','realized_range_ols')}
            for p in sorted({r['partition'] for r in predictions})},
       'limits':['Complete overnight slots required; no missing-bar fill.',
                 'Negative forecasts retained, not clipped post hoc. Alpha=10, unpenalized intercept.',
                 '20-date warmup is an explicit engineering convention; no R4 confirmatory claim.',
                 'No same-date target used for prediction, standardization or coefficient fitting.']}
