"""Frozen R001 experiments on existing immutable research datasets; no trading effects."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics
import subprocess

from ict_cockpit.analysis import research as r, research_fvg as f, research_databento as db
from ict_cockpit.analysis.market_time import futures_trading_day_for

PROTOCOL_DIR = Path(__file__).resolve().parents[1]/'research_protocols/r001_v1'
PROTOCOL_HASH = '1afef452b5be1f300e1ddf165fd98e23288de55dd5f0825a6cdb7984f7e8d1be'
VERSION = 'r001-frozen-v1.1'
TICK = Decimal('.25')
FIVE = timedelta(minutes=5)


def protocol():
    raw=(PROTOCOL_DIR/'R001_EXPERIMENT_FREEZE_v1.0.json').read_bytes()
    if sha256(raw).hexdigest()!=PROTOCOL_HASH:
        raise ValueError('Frozen protocol checksum mismatch; new protocol needs a separate version')
    return json.loads(raw)


def formation(stamp):
    t=stamp.astimezone(f.MARKET_TIMEZONE)
    return t.hour==10 and t.minute in range(5,60,5) and not t.second and not t.microsecond


def ticks(side, reference, outcome):
    return Decimal(side)*(outcome-reference)/TICK


def pre_a_volatility(bars, stamp):
    """12 TRs with bars ending <= A open; prior close starts 65m before A."""
    a_open=stamp-3*FIVE
    seq=[bars[a_open-(13-i)*FIVE] for i in range(13)]
    return statistics.median([max(b.high-b.low,abs(b.high-a.close),abs(b.low-a.close))
                              for a,b in zip(seq,seq[1:])])


def prepare(inputs, manifest):
    protocol()
    admission = manifest.get('admission_v1_2')
    if 'admission_v1_2' in manifest and admission is None:
        raise ValueError('Admission cannot be null')
    if admission is not None:
        from ict_cockpit.analysis.research_source_readiness import verify_admission
        verify_admission(admission)
    core_manifest = {k:v for k,v in manifest.items() if k!='admission_v1_2'}
    r.exact_fields(core_manifest,('id','revision','start_date','end_date','source_basis','roll_policy',
        'contracts','days','exposure','unlock'), 'R001 sample manifest')
    r.text_fields(manifest,('id','revision','source_basis','roll_policy'))
    if manifest['roll_policy']!='explicit_day_contract_map_no_intraday_roll':
        raise ValueError('Explicit frozen day-contract map required')
    first,last=date.fromisoformat(manifest['start_date']),date.fromisoformat(manifest['end_date'])
    if last<first or len(manifest['days'])!=(last-first).days+1:
        raise ValueError('Enumerate every date including closures and unknowns')
    datasets={}; indexed={}
    for supplied in inputs:
        bundle=db.verify(supplied) if supplied.get('format')==db.REVISION else supplied
        bars=f.validate_nq(bundle)
        key=bundle['dataset_id']
        if key in datasets:raise ValueError('Duplicate dataset')
        datasets[key]=bundle;indexed[key]={b.start:b for b in bars}
    if set(manifest['contracts'])!=set(datasets):raise ValueError('Every dataset needs exact contract/expiry mapping')
    for key,c in manifest['contracts'].items():
        r.exact_fields(c,('contract','last_trade','source'), 'contract mapping')
        r.text_fields(c,('contract','last_trade','source'))
        if c['contract']!=datasets[key]['metadata']['contract']:raise ValueError('Contract identity mismatch')
        r.instant(c['last_trade'])
    source_hash=r.digest({k:v['source_sha256'] for k,v in sorted(datasets.items())})
    admission_days = {}
    if admission is not None:
        if [d['date'] for d in admission['days']] != [d['date'] for d in manifest['days']]:
            raise ValueError('Admission/sample date mismatch')
        admission_days={d['date']:d for d in admission['days']}
        for d in manifest['days']:
            a=admission_days[d['date']]
            raw=datasets[d['dataset_id']]['metadata']['contract']
            canonical=a['contract']
            if raw not in (canonical,canonical[:-2]+canonical[-1]):
                raise ValueError('Admission contract/source mismatch')
            if a.get('dataset_id')!=d['dataset_id']:
                raise ValueError('Admission dataset binding mismatch')
            if a.get('dataset_source_sha256')!=datasets[d['dataset_id']]['source_sha256']:
                raise ValueError('Admission price source mismatch')
    days=[]
    reasons=set(protocol()['data_contract']['excluded_day_reasons'])
    if not isinstance(manifest['exposure'],list):raise ValueError('Exposure ledger required')
    for x in manifest['exposure']:
        r.exact_fields(x,('date','classification','reason'), 'exposure')
        date.fromisoformat(x['date']);r.text_fields(x,('reason',))
        if x['classification'] not in ('qa','development','previously_viewed'):raise ValueError('Invalid exposure classification')
    exposed={x['date'] for x in manifest['exposure']}
    # Known project QA exposure cannot be removed by omitting it from a new manifest.
    exposure_record=json.loads((PROTOCOL_DIR.parent/'known_exposure.json').read_text())
    exposed.update(exposure_record['qa_dates'])
    for i,item in enumerate(manifest['days']):
        r.exact_fields(item,('date','dataset_id','calendar_status','calendar_source','open','close',
                             'partition','quality_exclusion'), 'sample day')
        day=date.fromisoformat(item['date'])
        if day!=first+timedelta(days=i):raise ValueError('Duplicate, omitted or unordered calendar date')
        if item['partition'] not in ('development','validation','holdout'):raise ValueError('Invalid partition')
        if item['partition']=='development' and not 2020<=day.year<=2023:
            raise ValueError('Frozen development partition is 2020-2023; other exposed dates are QA only')
        if item['partition']=='validation' and not 2024<=day.year<=2025:
            raise ValueError('Frozen validation partition is 2024-2025')
        if item['partition']=='holdout' and item['date'] in exposed:
            raise ValueError('Previously exposed/QA date cannot be declared untouched holdout')
        key=item['dataset_id']
        if key not in datasets:raise ValueError('Unknown mapped dataset')
        if item['calendar_status'] not in ('verified_open','closed','unknown'):
            raise ValueError('Invalid calendar state')
        if not item['calendar_source']:raise ValueError('Calendar provenance required')
        if item['quality_exclusion'] is not None and item['quality_exclusion'] not in reasons:
            raise ValueError('Unknown quality exclusion')
        row={**item,'contract':datasets[key]['metadata']['contract'],'reason':None,'missing_slots':[]}
        days.append(row)
        if admission is not None:
            a=admission_days[item['date']]
            row['admission_status']=a['primary_status']; row['admission_reason_flags']=a['reason_flags']
            if a['primary_status']!='ADMITTED':
                row['reason']=('exchange_closed' if a['primary_status']=='WEEKEND' or (a['primary_status']=='SCHEDULED_INELIGIBLE' and a['gates']['calendar']=='closed') else 'sample_admission_v1_2')
                continue
        if item['calendar_status']=='unknown':row['reason']='market_calendar_unverified';continue
        if item['calendar_status']=='closed' or day.weekday()>=5:row['reason']='exchange_closed';continue
        if item['quality_exclusion']:row['reason']=item['quality_exclusion'];continue
        op,cl=r.instant(item['open']),r.instant(item['close'])
        if not op<cl:raise ValueError('Invalid market session')
        start,end=f.local(day,'08:45'),f.local(day,'11:30')
        if start<op or end>cl:row['reason']='early_close_affecting_window';continue
        if end>r.instant(manifest['contracts'][key]['last_trade']):
            row['reason']='source_quality_exclusion';row['detail']='after declared last trade';continue
        missing=[start+j*FIVE for j in range(33) if start+j*FIVE not in indexed[key]]
        if missing:row['reason']='coverage_gap';row['missing_slots']=[t.isoformat() for t in missing]
    return datasets,indexed,days,source_hash


def require_unlocked(manifest,source_hash):
    if not any(d['partition']=='holdout' for d in manifest['days']):return
    u=manifest['unlock']
    r.exact_fields(u,('who','time','reason','protocol_version','source_hash','prior_exposure_attestation','locked_manifest_sha256'), 'holdout unlock')
    r.text_fields(u,tuple(u));r.instant(u['time'])
    locked={**manifest,'unlock':None}
    if u['source_hash']!=source_hash or u['protocol_version']!='1.0.0' or u['locked_manifest_sha256']!=r.digest(locked):
        raise ValueError('Unlock must bind the exact locked manifest, sources and protocol')


def qa(inputs,manifest):
    datasets,_,days,source_hash=prepare(inputs,manifest)
    return {'protocol_sha256':PROTOCOL_HASH,'manifest_sha256':r.digest(manifest),'source_hash':source_hash,
            'dataset_ids':sorted(datasets),'days':days,'label_access':'NOT_RUN',
            'exclusions':dict(Counter(d['reason'] for d in days if d['reason']))}


def label(bars, stamp, side, reference, minutes, day):
    end=stamp+timedelta(minutes=minutes)
    future=[bars.get(stamp+i*FIVE) for i in range(minutes//5)]
    if any(b is None for b in future):return None,'missing_horizon'
    if end>r.instant(day['close']) or futures_trading_day_for(stamp)!=futures_trading_day_for(end):
        return None,'boundary_crossing'
    if end.astimezone(f.MARKET_TIMEZONE).date().isoformat()!=day['date']:
        return None,'partition_crossing'
    return float(ticks(side,reference,future[-1].close)),'observed_retrospectively'


def inventory(inputs,manifest):
    datasets,indexed,days,source_hash=prepare(inputs,manifest)
    require_unlocked(manifest,source_hash)  # before any event, control, or outcome computation
    events=[];controls=[];matches=[];eligible=[]
    for day in days:
        if day['reason']:continue
        bars=indexed[day['dataset_id']];dt=date.fromisoformat(day['date']);ev=[]
        for minute in range(5,60,5):
            stamp=f.local(dt,f'10:{minute:02d}');a,b,c=[bars[stamp-j*FIVE] for j in (3,2,1)]
            side,lo,hi=f.classify(a,c)
            if not side:continue
            eid=r.digest([datasets[day['dataset_id']]['source_sha256'],'NQ',day['contract'],c.start.isoformat(),side,1])
            event={'id':eid,'date':day['date'],'contract':day['contract'],'partition':day['partition'],
                'time':stamp.isoformat(),'clock':f'10:{minute:02d}','side':side,'reference':str(c.close),
                'gap_ticks':str((hi-lo)/TICK),'pre_a_volatility':str(pre_a_volatility(bars,stamp)),
                'ordinal':len(ev)+1,'labels':{},'label_status':{}}
            for horizon in (15,30):
                value,status=label(bars,stamp,side,c.close,horizon,day)
                event['labels'][str(horizon)]=value;event['label_status'][str(horizon)]=status
            ev.append(event);events.append(event)
        day['event_ids']=[e['id'] for e in ev]
        day['first']=ev[0]['id'] if ev else None;day['second']=ev[1]['id'] if len(ev)>1 else None
        day['policies']={}
        for h in (15,30):
            day['policies'][str(h)]={name:ev[i]['labels'][str(h)] if len(ev)>i else 0.0 for i,name in enumerate(('first','second'))}
        stamp=f.local(dt,'10:15');c,prev=bars[stamp-FIVE],bars[stamp-2*FIVE]
        sign=(c.close>prev.close)-(c.close<prev.close)
        fixed={'date':day['date'],'time':stamp.isoformat(),'side':sign,'reference':str(c.close),
               'labels':{str(h):label(bars,stamp,sign,c.close,h,day)[0] for h in (15,30)},
               'pre_reference_volatility':str(pre_a_volatility(bars,stamp+3*FIVE))}
        controls.append(fixed);day['fixed']=fixed
        if ev:
            case=ev[0];v=Decimal(case['pre_a_volatility']);pool=[]
            if v>0:
                for donor in eligible[-60:]:
                    # Never condition on events later than the same clock, or future labels.
                    if any(e['clock']<=case['clock'] for e in donor['_events']):continue
                    dbars=indexed[donor['dataset_id']];t=f.local(date.fromisoformat(donor['date']),case['clock'])
                    dv=pre_a_volatility(dbars,t)
                    if dv<=0:continue
                    distance=abs(math.log(float(v/dv)))
                    if distance<=.5:pool.append((distance,-date.fromisoformat(donor['date']).toordinal(),donor['contract'],donor,t))
            chosen=sorted(pool,key=lambda x:x[:3])[:3]
            record={'case_id':case['id'],'case_date':day['date'],'partition':day['partition'],
                    'status':'matched' if chosen else 'unmatched','reason':None if chosen else ('zero_volatility' if v<=0 else 'no_eligible_donor'),
                    'donors':[],'contrasts':{}}
            for distance,_,_,donor,t in chosen:
                bs=indexed[donor['dataset_id']];reference=bs[t-FIVE].close
                record['donors'].append({'date':donor['date'],'dataset_id':donor['dataset_id'],'contract':donor['contract'],
                    'clock':case['clock'],'pseudo_time':t.isoformat(),'feature_available_at':t.isoformat(),
                    'label_available_at':{str(h):(t+timedelta(minutes=h)).isoformat() for h in (15,30)},
                    'log_distance':distance,'pre_a_volatility':str(pre_a_volatility(bs,t)),
                    'reference':str(reference),'borrowed_side':case['side'],
                    'labels':{str(h):label(bs,t,case['side'],reference,h,donor)[0] for h in (15,30)}})
            for h in ('15','30'):
                vals=[x['labels'][h] for x in record['donors']]
                record['contrasts'][h]=case['labels'][h]-statistics.mean(vals) if vals and None not in vals and case['labels'][h] is not None else None
            matches.append(record)
        day['_events']=ev;eligible.append(day)
    for d in eligible:d.pop('_events')
    return {'protocol_sha256':PROTOCOL_HASH,'manifest_sha256':r.digest(manifest),'source_hash':source_hash,
            'days':days,'events':events,'controls':controls,'matches':matches}


def policy_summary(days,matches,h='15'):
    valid=[d for d in days if not d['reason']]
    def avg(xs):
        xs=[x for x in xs if x is not None]
        return statistics.mean(xs) if xs else None
    first=[d['policies'][h]['first'] for d in valid];second=[d['policies'][h]['second'] for d in valid]
    both=[d for d in valid if d['second']]
    return {'eligible_dates':len(valid),'excluded_dates_by_reason':dict(Counter(d['reason'] for d in days if d['reason'])),
       'event_dates':sum(bool(d['first']) for d in valid),'no_event_dates':sum(not d['first'] for d in valid),
       'all_events':sum(len(d['event_ids']) for d in valid),'second_events':sum(bool(d['second']) for d in valid),
       'first_exposure_rate':sum(bool(d['first']) for d in valid)/len(valid) if valid else None,
       'second_exposure_rate':sum(bool(d['second']) for d in valid)/len(valid) if valid else None,
       'matched_cases':sum(m['status']=='matched' for m in matches),'unmatched_cases':sum(m['status']=='unmatched' for m in matches),
       'labeled_first_events':sum(d['first'] is not None and d['policies'][h]['first'] is not None for d in valid),
       'first_metric_dates':sum(a is not None for a in first),'second_metric_dates':sum(a is not None for a in second),
       'paired_metric_dates':sum(a is not None and b is not None for a,b in zip(first,second)),
       'metric_missing_days':sum(a is None or b is None for a,b in zip(first,second)),
       'first_policy_mean_ticks_per_eligible_day':avg(first),'second_policy_mean_ticks_per_eligible_day':avg(second),
       'fixed_clock_mean_ticks_per_eligible_day':avg([d['fixed']['labels'][h] for d in valid]),
       'fixed_signal_dates':sum(d['fixed']['side']!=0 for d in valid),
       'R1_matched_excess_ticks':avg([m['contrasts'][h] for m in matches]),
       'R3_first_minus_second_ticks':avg([a-b for a,b in zip(first,second) if a is not None and b is not None]),
       'both_event_dates':len(both),'both_events_conditional_first_minus_second_ticks':avg([
           d['policies'][h]['first']-d['policies'][h]['second'] for d in both
           if d['policies'][h]['first'] is not None and d['policies'][h]['second'] is not None])}


def evaluate(inputs,manifest):
    from ict_cockpit.analysis.research_statistics import inference
    result=inventory(inputs,manifest)
    secondary=normalized_secondary(result)
    result['normalized_secondary']=secondary
    result['partitions']={}
    for partition in ('development','validation','holdout'):
        days=[d for d in result['days'] if d['partition']==partition]
        if not days:continue
        matches=[m for m in result['matches'] if m['partition']==partition]
        result['partitions'][partition]={'primary':policy_summary(days,matches),
          'secondary_30m':policy_summary(days,matches,'30'),
          'annual':{year:policy_summary([d for d in days if d['date'][:4]==year],[m for m in matches if m['case_date'][:4]==year]) for year in sorted({d['date'][:4] for d in days})},
          'uncertainty':inference(days,matches,partition,[e for e in result['events'] if e['partition']==partition])}
    result['tested_variants_ledger']=['exploratory.pre_A_volatility_normalized_15m','R1.primary.15m.matched_first','R3.primary.15m.first_minus_second',
        'exploratory.30m','exploratory.fixed_1015','exploratory.both_events_subset','exploratory.annual','exploratory.block_lengths_5_10_40']
    result['limits']=['Signed ticks are descriptive price changes, never executable P&L or fills.',
        'Matching is conditional association with borrowed counterfactual side, not causal/tradable evidence.',
        'Calendar, contract, licensing and exposure attestations require independent source verification.',
        'Research cannot adopt a Trade Plan or authorize capital.']
    return result


def fingerprint():
    from ict_cockpit.analysis import research_statistics, research_r4
    return {**f.fingerprint(),'known_exposure.json':sha256((PROTOCOL_DIR.parent/'known_exposure.json').read_bytes()).hexdigest(),'research_r001.py':sha256(Path(__file__).read_bytes()).hexdigest(),
            'research_statistics.py':sha256(Path(research_statistics.__file__).read_bytes()).hexdigest(),
            'research_r4.py':sha256(Path(research_r4.__file__).read_bytes()).hexdigest()}


def make_result(inputs,manifest,analysis='R1_R3'):
    if analysis not in ('R1_R3','R4'):raise ValueError('Unknown frozen analysis')
    from ict_cockpit.analysis import research_r4, research_statistics as stats
    result=evaluate(inputs,manifest) if analysis=='R1_R3' else research_r4.evaluate(inputs,manifest)
    root=Path(__file__).resolve().parents[3]
    try:commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):commit='unavailable-use-source-fingerprints'
    try:dirty=bool(subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True,stderr=subprocess.DEVNULL).strip())
    except (OSError,subprocess.CalledProcessError):dirty=None
    payload={'code_dirty':dirty,'format':VERSION,'analysis':analysis,'recorded_at':datetime.now(timezone.utc).isoformat(),'engine_sources':fingerprint(),
             'code_commit_sha':commit,'statistical_delta':stats.delta(),
             'statistical_delta_sha256':stats.DELTA_HASH,'protocol':protocol(),'manifest':manifest,'result':result,'calculation_id':r.digest(result)}
    return {'artifact_id':r.digest(payload),**payload}


def verify_result(inputs,artifact):
    r.exact_fields(artifact,('artifact_id','statistical_delta','statistical_delta_sha256','code_dirty','format','analysis','recorded_at','engine_sources','code_commit_sha','protocol','manifest','result','calculation_id'),'R001 artifact')
    from ict_cockpit.analysis import research_statistics as stats
    if artifact['statistical_delta']!=stats.delta() or artifact['statistical_delta_sha256']!=stats.DELTA_HASH:
        raise ValueError('Statistical delta differs')
    r.instant(artifact['recorded_at'])
    if artifact['format']!=VERSION or artifact['engine_sources']!=fingerprint() or artifact['protocol']!=protocol():raise ValueError('Engine/protocol differs')
    if artifact['artifact_id']!=r.digest({k:v for k,v in artifact.items() if k!='artifact_id'}):raise ValueError('Artifact changed')
    from ict_cockpit.analysis import research_r4
    if artifact['analysis'] not in ('R1_R3','R4'):raise ValueError('Unknown frozen analysis')
    result=evaluate(inputs,artifact['manifest']) if artifact['analysis']=='R1_R3' else research_r4.evaluate(inputs,artifact['manifest'])
    if r.canonical(result)!=r.canonical(artifact['result']) or r.digest(result)!=artifact['calculation_id']:raise ValueError('Reproduction differs')


def report_text(artifact):
    """Human-readable report derived solely from an already verified artifact."""
    lines=['# Frozen R001 research report',
           'Source basis: '+artifact['manifest']['source_basis'],
           'Protocol: ict-r001-experiment-freeze@1.0.0 / '+PROTOCOL_HASH,
           'Statistical amendment: '+artifact['statistical_delta']['schema_id']+'@1.1.0 / '+artifact['statistical_delta_sha256'],
           'Calculation: '+artifact['calculation_id'],
           'Signed price displacement is not fills, P&L or an established edge.']
    if artifact['analysis']=='R4':
        lines+=['R4 is exploratory; no confirmatory multiplicity claim.',
                'MAE in NQ points: '+json.dumps(artifact['result']['mae_by_partition'],sort_keys=True),
                'Incomplete overnight dates: '+str(artifact['result']['missing_overnight_dates'])]
    else:
        for name,p in artifact['result']['partitions'].items():
            v=p['primary'];u=p['uncertainty']
            lines+=['', '## '+name, 'Assessment: '+u['family_status'],
                f"Eligible dates {v['eligible_dates']}; no-event dates {v['no_event_dates']}; matched {v['matched_cases']}; unmatched {v['unmatched_cases']}.",
                'Excluded: '+json.dumps(v['excluded_dates_by_reason'],sort_keys=True)]
            for k in ('R1_matched_excess_ticks','R3_first_minus_second_ticks'):
                value=v[k];direction='missing' if value is None else 'positive' if value>0 else 'negative' if value<0 else 'null'
                lines.append(f'{k}: {value} ({direction}; descriptive ticks).')
            lines+=['R1 always withheld; diagnostic p is not nominal inference.',
                    'Governing basic CI / diagnostic percentile CI: '+json.dumps(u['primary'],sort_keys=True),
                    'Holm adjusted: '+json.dumps(u['holm_two_sided_adjusted'],sort_keys=True),
                    'Donor dependence unresolved: '+str(u['R1_dependence_unresolved']),
                    'No automatic strategy promotion or financial authorization.']
    return '\n'.join(lines)+'\n'


def normalize_outcome(value, volatility_points):
    if value is None:
        return {'value':None,'reason':'missing_label'}
    if volatility_points is None:
        return {'value':None,'reason':'missing_pre_reference_volatility'}
    v=Decimal(volatility_points)
    if not v.is_finite() or v<=0:
        return {'value':None,'reason':'zero_or_invalid_pre_reference_volatility'}
    return {'value':float(Decimal(str(value))/(v/TICK)),'reason':None}


def normalized_secondary(result):
    """Additive dimensionless secondary; never changes primary cohort or matching."""
    events={e['id']:e for e in result['events']}
    event_values={k:normalize_outcome(e['labels']['15'],e['pre_a_volatility']) for k,e in events.items()}
    rows=[];contrasts=[]
    for d in result['days']:
        if d['reason']:continue
        pol={k:event_values[d[k]] if d[k] else {'value':0.0,'reason':'no_signal'} for k in ('first','second')}
        a,b=pol['first']['value'],pol['second']['value']
        fixed=d['fixed'];fv=normalize_outcome(fixed['labels']['15'],fixed['pre_reference_volatility'])
        if not fixed['side']:fv={'value':0.0,'reason':'no_signal'}
        rows.append({'date':d['date'],'partition':d['partition'],'policies':pol,
                     'contrast':a-b if a is not None and b is not None else None,'fixed':fv})
    for m in result['matches']:
        case=event_values[m['case_id']]
        donors=[normalize_outcome(d['labels']['15'],d['pre_a_volatility']) for d in m['donors']]
        vals=[d['value'] for d in donors]
        value=case['value']-statistics.mean(vals) if case['value'] is not None and vals and None not in vals else None
        contrasts.append({'case_date':m['case_date'],'partition':m['partition'],'case':case,'donors':donors,
                          'contrast':value,'reason':None if value is not None else 'unmatched_or_missing_normalization'})
    summaries={}
    for p in sorted({d['partition'] for d in rows}):
        rr=[r for r in rows if r['partition']==p];cc=[c for c in contrasts if c['partition']==p]
        def mean(xs):
            xs=[x for x in xs if x is not None]
            return statistics.mean(xs) if xs else None
        summaries[p]={'R1_mean':mean([c['contrast'] for c in cc]),'R3_mean':mean([r['contrast'] for r in rr]),
                      'R1_labeled_n':sum(c['contrast'] is not None for c in cc),
                      'R3_labeled_n':sum(r['contrast'] is not None for r in rr),
                      'R3_missing_n':sum(r['contrast'] is None for r in rr),'eligible_n':len(rr)}
    # Pre-event comparison ledger permits covariate/calendar coverage inspection without future scales.
    coverage=[{'date':m['case_date'],'matched':m['status']=='matched','clock':events[m['case_id']]['clock'],
               'side':events[m['case_id']]['side'],'pre_a_volatility':events[m['case_id']]['pre_a_volatility'],
               'contract':events[m['case_id']]['contract']} for m in result['matches']]
    coverage_groups={}
    for group in (True,False):
        subset=[c for c in coverage if c['matched']==group]
        vols=[Decimal(c['pre_a_volatility']) for c in subset]
        coverage_groups['matched' if group else 'unmatched']={
            'n':len(subset),'median_pre_a_TR_points':str(statistics.median(vols)) if vols else None,
            'clock_counts':dict(Counter(c['clock'] for c in subset)),
            'side_counts':dict(Counter(str(c['side']) for c in subset)),
            'contract_counts':dict(Counter(c['contract'] for c in subset)),
            'weekday_counts':dict(Counter(str(date.fromisoformat(c['date']).weekday()) for c in subset)),
            'year_counts':dict(Counter(c['date'][:4] for c in subset))}
    return {'status':'EXPLORATORY_ONLY','units':'dimensionless','events':event_values,
            'matched_unmatched_pre_event_comparison':coverage_groups,
            'days':rows,'matches':contrasts,'partitions':summaries,'coverage_pre_event_ledger':coverage}
