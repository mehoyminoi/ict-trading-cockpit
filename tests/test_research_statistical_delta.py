"""Production functions against frozen external cases and adversarial synthetic data."""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import importlib.util
import json
import statistics
import pytest
from ict_cockpit.analysis import research_statistics as s, research_r001 as r

CASES=json.loads((s.DELTA_DIR/'STAT_ACCEPTANCE_CASES.json').read_text())['cases']
spec=importlib.util.spec_from_file_location('independent_stat_oracle',s.DELTA_DIR/'stat_oracle.py')
o=importlib.util.module_from_spec(spec); spec.loader.exec_module(o)


def matches(cases):
    return [{'case_date':c['case'],'case_id':c['case'],'status':'matched','contrasts':{'15':1},
             'donors':[{'date':d,'pseudo_time':f'{d}T15:{i:02d}:00+00:00'} for i,d in enumerate(c['donors'])]} for c in cases]


@pytest.mark.parametrize('c',CASES,ids=lambda c:c['id'])
def test_supplied_acceptance_cases_against_production(c):
    fn=c['function']
    if fn=='centered_p':
        v=s.summarize_bootstrap(c['T'],c['boot'])['p_two_sided']
        assert v==pytest.approx(c['expected'])==pytest.approx(o.centered_p(c['T'],c['boot']))
        if 'raw_wrong' in c: assert v!=c['raw_wrong']
    elif fn=='basic_CI': assert s.summarize_bootstrap(c['T'],c['boot'])['CI_basic']==pytest.approx(c['expected_basic'])
    elif fn=='vol_norm': assert r.normalize_outcome(c['signed_ticks'],str(statistics.median(c['pre_a_tr_ticks'])*.25))['value']==c['expected']
    elif fn=='r1_dep_flags':
        v=s.donor_diagnostics(matches(c['cases']),len(c['cases']))
        assert bool(v['reused_donors'])==c['expected_reuse']
        assert bool(v['donor_also_case_dates'])==c['expected_overlap']
    elif fn=='support': assert s.support_gate({'nonoverlap_block_count':c['N']//20,'informative_block_count':c['informative_chunks'],'informative_day_count':c['informative_days']})==c['expected']
    elif fn=='holm_one_eligible': assert s.holm({'R1':None,'R3':c['p']})=={'R1':None,'R3':c['expected']}
    elif fn=='holm_two': assert list(s.holm(dict(zip(('R1','R3'),c['ps']))).values())==c['expected']
    elif fn=='r3_day_mean': assert s.moving_block(c['values'],20)['estimate']==c['expected']
    elif fn=='component_diag':
        v=s.dependency_clusters(matches(c['cases']))
        assert v['components']==c['expected_components']
        assert v['largest_case_fraction']==c['expected_largest_case_fraction']
        assert v['status']=='EXPLORATORY_ONLY'
    elif fn=='inference_discordant': assert s.inference_discordant(c['p'],*c['ci'])==c['expected']
    else: pytest.fail('Unmapped normative case')


def days(values):
    return [{'date':(date(2024,1,1)+timedelta(days=i)).isoformat(),'reason':None,
             'first':str(i) if v else None,'policies':{'15':{'first':v,'second':0}}} for i,v in enumerate(values)]


def test_frozen_bytes_and_hashes():
    for folder in (r.PROTOCOL_DIR,s.DELTA_DIR):
        for line in (folder/('MANIFEST.sha256' if folder==r.PROTOCOL_DIR else 'SHA256SUMS.txt')).read_text().splitlines():
            digest,name=line.split(maxsplit=1)
            assert sha256((folder/name.lstrip('*')).read_bytes()).hexdigest()==digest
    assert r.protocol()['version']=='1.0.0' and s.delta()['version']=='1.1.0'


def test_full_index_nulls_closures_and_qa_boundaries():
    ds=days([1,0,2,0,3,0]);ds[1]['reason']='exchange_closed';ds[3]['reason']='coverage_gap'
    ds[5]['policies']['15']['first']=None
    runs,missing=s.metric_runs(ds,[],'R3')
    assert runs==[[1,2],[3]] and missing==[ds[5]['date']]
    ms=matches([{'case':ds[0]['date'],'donors':['2023-12-01']}])
    runs,_=s.metric_runs(ds,ms,'R1')
    assert runs==[[1,None],[None,None]] # no-match is null, not zero or compacted


def test_original_chunk_counts_fragmentation_and_sparse_information():
    assert s.support_counts([[1]*399])['nonoverlap_block_count']==19
    assert s.support_gate(s.support_counts([[1]*400]))
    assert s.support_counts([[1]*199,[1]*201])['nonoverlap_block_count']==19
    assert not s.support_gate(s.support_counts([[1]*49+[0]*351]))
    assert not s.support_gate(s.support_counts([[1]*180+[0]*220])) # only 9 informative chunks


def test_zero_and_constant_variance_never_nominal():
    for val in (0,1):
        z=s.inference(days([val]*400),[],'validation')
        assert z['primary']['R3']['p_nominal_or_null'] is None
        assert z['holm_two_sided_adjusted']=={'R1':None,'R3':None}
        assert 'WITHHELD_SUPPORT:zero_bootstrap_variability' in z['primary']['R3']['withheld_reasons']


def test_r1_always_withheld_even_with_clean_support_and_no_reused_donors():
    ds=days([1+(i%7) for i in range(500)])
    ms=matches([{'case':d['date'],'donors':[f'donor-{i}']} for i,d in enumerate(ds)])
    for i,m in enumerate(ms):m['contrasts']['15']=i%7+1
    z=s.inference(ds,ms,'validation')
    assert z['match_coverage']==1 and z['donor_unique_dates']==500
    assert not z['reused_donors'] and not z['donor_also_case_dates']
    assert z['primary']['R1']['status']==s.R1_STATUS
    assert z['primary']['R1']['p_nominal_or_null'] is None
    p=z['primary']['R3']['p_nominal_or_null']
    assert p is not None and z['holm_two_sided_adjusted']['R3']==min(1,2*p)
    assert not z['confirmatory_claim_permitted']


def test_missing_label_blocks_nominal_and_never_fills_zero():
    ds=days([1+i%7 for i in range(500)]);ds[200]['policies']['15']['first']=None
    z=s.inference(ds,[],'validation')
    assert z['primary']['R3']['run_lengths']==[200,299]
    assert z['primary']['R3']['eligible_dates']==499
    assert z['missing_label_dates']['R3']==[ds[200]['date']]
    assert z['primary']['R3']['p_nominal_or_null'] is None


def test_donor_date_overlap_is_not_event_overlap():
    ms=matches([{'case':'2024-01-02','donors':['2024-01-01']},{'case':'2024-01-03','donors':['2024-01-01']},{'case':'2024-01-01','donors':['2023-12-29']}])
    ev=[{'id':m['case_id'],'date':m['case_date'],'time':m['case_date']+'T15:45:00+00:00'} for m in ms]
    z=s.donor_diagnostics(ms,3,ev)
    assert z['date_overlap_count']==1 and z['event_overlap_memberships']==0
    assert z['donor_ess']==pytest.approx(9/5)
    ev[2]['time']='2024-01-01T15:00:00+00:00'
    assert s.donor_diagnostics(ms,3,ev)['event_overlap_memberships']==2


def test_streams_deterministic_and_not_shared():
    assert len({s.stream_seed(m,n) for m in ('R1','R3') for n in (5,10,20,40)})==8
    x=[i%7-2 for i in range(40)]
    assert s.moving_block(x,20)==s.moving_block(x,20)
    with pytest.raises(ValueError):s.moving_block([1,float('nan')],20)
    with pytest.raises(ValueError):s.moving_block(x,20,runs=[x[:-1]])


def test_normalization_uses_each_own_prospective_scale():
    ev={'id':'case','date':'2024-01-02','clock':'10:05','side':1,'contract':'NQH4','labels':{'15':10},'pre_a_volatility':'.5'}
    m={'case_id':'case','case_date':ev['date'],'partition':'validation','status':'matched','donors':[{'labels':{'15':8},'pre_a_volatility':'1'}]}
    z=r.normalized_secondary({'events':[ev],'days':[],'matches':[m]})
    assert z['matches'][0]['contrast']==3 # 10/2 - 8/4, NOT (10-8)/2
    assert r.normalize_outcome(10,'0')['value'] is None
    assert r.normalize_outcome(10,None)['value'] is None
    assert r.normalize_outcome(None,'1')['value'] is None


def test_prospective_volatility_ignores_all_post_a_prices():
    from test_research_r001 import sample
    from ict_cockpit.analysis import research_fvg as f
    inputs,m=sample(('flat','bull'))
    _,ix,ds,_=r.prepare(inputs,m)
    bars=ix[ds[-1]['dataset_id']];stamp=f.local(date.fromisoformat(ds[-1]['date']),'10:05')
    v=r.pre_a_volatility(bars,stamp)
    before={t:b for t,b in bars.items() if t<stamp-3*r.FIVE}
    assert r.pre_a_volatility(before,stamp)==v
    del before[min(before)]
    # Required prior-close bar cannot be fabricated.
    before.pop(stamp-16*r.FIVE,None)
    with pytest.raises(KeyError):r.pre_a_volatility(before,stamp)
