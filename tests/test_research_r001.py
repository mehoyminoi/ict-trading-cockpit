import copy
from datetime import date,timedelta,datetime
from decimal import Decimal
from pathlib import Path
import json
import subprocess
import sys
import statistics

import pytest
from ict_cockpit.analysis import research as r, research_r001 as x, research_fvg as f, research_statistics as s, research_r4 as q


def sample(kinds=('flat','flat','bull'), start='2025-09-01', overnight=False):
    days=[];lines=['timestamp,open,high,low,close,volume'];current=date.fromisoformat(start)
    for kind in kinds:
        while current.weekday()>=5:
            days.append((current,'closed'));current+=timedelta(days=1)
        days.append((current,kind));current+=timedelta(days=1)
    for day,kind in days:
        if kind=='closed':continue
        begin=f.local(day-timedelta(days=1),'18:00') if overnight else f.local(day,'08:45')
        end=f.local(day,'11:30');count=int((end-begin)/x.FIVE)
        for i in range(count):
            t=begin+i*x.FIVE;clock=t.astimezone(f.MARKET_TIMEZONE).strftime('%H:%M')
            p=100
            if kind in ('bull','bear') and day==t.astimezone(f.MARKET_TIMEZONE).date() and clock>='10:00':p=104 if kind=='bull' else 96
            if kind=='one' and clock=='10:00':p=104
            if kind=='gap' and clock=='09:00':continue
            lines.append(f'{t.isoformat()},{p},{p+1},{p-1},{p},10')
    meta=dict(instrument='NQ',contract='NQZ25',adjustment='unadjusted',source='SYNTHETIC',retrieved_at='2026-12-03T00:00:00Z',timestamp_semantics='bar_open',interval_seconds=300,price_unit='index_points',coverage_note='INVENTED')
    b=r.make_dataset(('\n'.join(lines)+'\n').encode(),meta);key=b['dataset_id']
    m=dict(id='synthetic-freeze',revision='1',start_date=str(days[0][0]),end_date=str(days[-1][0]),source_basis='SYNTHETIC',
      roll_policy='explicit_day_contract_map_no_intraday_roll',contracts={key:dict(contract='NQZ25',last_trade='2025-12-19T14:30:00Z',source='SYNTHETIC')},
      days=[dict(date=str(d),dataset_id=key,calendar_status='closed' if k=='closed' else 'verified_open',calendar_source='SYNTHETIC',
          open=f.local(d-timedelta(days=1),'18:00').isoformat(),close=f.local(d,'17:00').isoformat(),partition='validation',quality_exclusion=None) for d,k in days],exposure=[],unlock=None)
    return [b],m


def replace_dataset(inputs,m,raw):
    old=inputs[0]['dataset_id'];b=r.make_dataset(raw,inputs[0]['metadata']);m=copy.deepcopy(m);new=b['dataset_id']
    m['contracts'][new]=m['contracts'].pop(old)
    for d in m['days']:d['dataset_id']=new
    return [b],m


def test_frozen_package_checksums_and_independent_oracle():
    import hashlib
    for line in (x.PROTOCOL_DIR/'MANIFEST.sha256').read_text().splitlines():
        expected,name=line.split(maxsplit=1)
        assert hashlib.sha256((x.PROTOCOL_DIR/name).read_bytes()).hexdigest()==expected
    run=subprocess.run([sys.executable,str(x.PROTOCOL_DIR/'test_reference_cases.py')],capture_output=True)
    assert run.returncode==0,run.stderr
    assert x.protocol()['version']=='1.0.0'


def test_independent_reference_cases_against_production():
    from dataclasses import replace
    cases=json.loads((x.PROTOCOL_DIR/'REFERENCE_CASES.json').read_text())
    inputs,m=sample();bar=r.verify_dataset(inputs[0])[0]
    for c in cases['pattern_cases']:
        a=replace(bar,high=Decimal(str(c['A']['h'])),low=Decimal(str(c['A']['l'])))
        b=replace(bar,high=Decimal(str(c['C']['h'])),low=Decimal(str(c['C']['l'])))
        if 'expect_error' in c:
            assert b.low%x.TICK!=0;continue
        side,lo,hi=f.classify(a,b)
        got=None if not side else {'side':'bull' if side==1 else 'bear','gap_ticks':int((hi-lo)/x.TICK)}
        assert got==c['expect']
    for c in cases['formation_cases']:assert x.formation(r.instant(c['C_close_ny']))==c['eligible']
    for c in cases['outcome_cases']:
        assert x.ticks(1 if c['side']=='bull' else -1,Decimal(str(c['C_close'])),Decimal(str(c['future_15m_close'])))==c['signed_ticks']


def test_inventory_selection_matching_and_units():
    inputs,m=sample();z=x.inventory(inputs,m)
    assert len(z['events'])==2
    assert z['events'][0]['clock']=='10:05' and z['events'][1]['clock']=='10:10'
    match=z['matches'][0]
    assert match['status']=='matched' and len(match['donors'])==2
    assert [d['date'] for d in match['donors']]==['2025-09-02','2025-09-01']
    assert match['donors'][0]['log_distance']==0
    assert z['days'][0]['policies']['15']==dict(first=0.0,second=0.0)
    assert z['days'][2]['first']==z['events'][0]['id'] and z['days'][2]['second']==z['events'][1]['id']
    assert z['events'][0]['labels']['15']==0
    assert z['events'][0]['gap_ticks']=='8'
    assert z['events'][0]['pre_a_volatility']=='2'


def test_signed_ticks_and_fixed_control_recent_bar_only():
    inputs,m=sample(('bull',));raw=bytes.fromhex(inputs[0]['source_hex'])
    # Event at 10:05, outcome bar opens 10:15 and closes 10:20.
    lines=raw.decode().splitlines();new=[]
    for line in lines:
        if line.startswith(f.local(date(2025,9,1),'10:15').isoformat()):line=line.split(',')[0]+',105,106,104,105,10'
        new.append(line)
    inputs,m=replace_dataset(inputs,m,('\n'.join(new)+'\n').encode());z=x.inventory(inputs,m)
    assert z['events'][0]['labels']['15']==4
    assert z['controls'][0]['side']==0 # equal consecutive closes, not C-A momentum
    assert z['controls'][0]['labels']['15']==0


def test_qa_excludes_gaps_before_event_count_and_keeps_no_event():
    inputs,m=sample(('flat','gap','bull'));z=x.inventory(inputs,m)
    assert z['days'][1]['reason']=='coverage_gap'
    assert 'event_ids' not in z['days'][1]
    summary=x.policy_summary(z['days'],z['matches'])
    assert summary['eligible_dates']==2 and summary['no_event_dates']==1
    assert summary['excluded_dates_by_reason']=={'coverage_gap':1}


def test_future_price_mutation_does_not_change_matching_or_selection():
    inputs,m=sample();a=x.inventory(inputs,m)
    lines=bytes.fromhex(inputs[0]['source_hex']).decode().splitlines()
    for i,line in enumerate(lines):
        if line.startswith(f.local(date(2025,9,3),'10:15').isoformat()):lines[i]=line.split(',')[0]+',80,81,79,80,10'
    ii,mm=replace_dataset(inputs,m,('\n'.join(lines)+'\n').encode());b=x.inventory(ii,mm)
    assert a['events'][0]['clock']==b['events'][0]['clock']
    assert a['events'][0]['pre_a_volatility']==b['events'][0]['pre_a_volatility']
    assert [{k:v for k,v in d.items() if k!='dataset_id'} for d in a['matches'][0]['donors']]==[{k:v for k,v in d.items() if k!='dataset_id'} for d in b['matches'][0]['donors']]
    assert a['events'][0]['labels']['15']!=b['events'][0]['labels']['15']


def test_no_future_donor_and_no_earlier_fvg_in_risk_set():
    inputs,m=sample(('bull','bull','flat'));z=x.inventory(inputs,m)
    assert all(a['status']=='unmatched' for a in z['matches'])
    assert all(a['contrasts']['15'] is None for a in z['matches'])


def test_holdout_quarantine_and_exact_unlock():
    # Keep synthetic unlock acceptance independent of newly exposed 2020–2025 QA dates.
    inputs,m=sample(start='2027-09-01')
    bundle=r.make_dataset(bytes.fromhex(inputs[0]['source_hex']),{**inputs[0]['metadata'],'contract':'NQZ27'})
    inputs=[bundle];key=bundle['dataset_id']
    m['contracts']={key:dict(contract='NQZ27',last_trade='2027-12-17T14:30:00Z',source='SYNTHETIC')}
    for day in m['days']:day.update(dataset_id=key,partition='holdout')
    qa=x.qa(inputs,m);assert 'events' not in qa and qa['label_access']=='NOT_RUN'
    with pytest.raises((ValueError,TypeError)):x.inventory(inputs,m)
    m['unlock']=dict(who='test',time='2026-12-03T00:00:00Z',reason='synthetic acceptance',protocol_version='1.0.0',
        source_hash=qa['source_hash'],prior_exposure_attestation='SYNTHETIC; no real holdout assertion',locked_manifest_sha256=r.digest(m))
    assert x.inventory(inputs,m)['events']
    m['days'][0]['calendar_source']='changed'
    with pytest.raises(ValueError):x.inventory(inputs,m)


def test_previously_exposed_holdout_rejected():
    inputs,m=sample();m['days'][0]['partition']='holdout';m['exposure']=[dict(date=m['start_date'],classification='qa',reason='inspected sample')]
    with pytest.raises(ValueError):x.qa(inputs,m)


@pytest.mark.parametrize('mutation',['omit','duplicate','contract','expiry','unknown','early','roll'])
def test_calendar_and_mapping(mutation):
    inputs,m=sample()
    if mutation=='omit':m['days'].pop()
    elif mutation=='duplicate':m['days'][1]['date']=m['days'][0]['date']
    elif mutation=='contract':m['contracts'][inputs[0]['dataset_id']]['contract']='NQH25'
    elif mutation=='expiry':m['contracts'][inputs[0]['dataset_id']]['last_trade']='2025-08-01T00:00:00Z'
    elif mutation=='unknown':m['days'][0]['calendar_status']='unknown'
    elif mutation=='early':m['days'][0]['close']=f.local(date(2025,9,1),'11:00').isoformat()
    else:m['days'][0]['quality_exclusion']='contract_roll_within_required_window'
    if mutation in ('omit','duplicate','contract'):
        with pytest.raises(ValueError):x.qa(inputs,m)
    else:assert x.qa(inputs,m)['days'][0]['reason'] is not None


def test_holm_known_oracle_and_unknown_conservative():
    assert s.holm({'R1':.01,'R3':.04})=={'R1':.02,'R3':.04}
    assert s.holm({'R1':None,'R3':.01})=={'R3':.02,'R1':None}


def test_block_bootstrap_constant_null_and_determinism():
    a=s.moving_block([0.0]*40,20)
    assert a['ci95']==[0.0,0.0] and a['p_two_sided']==1 and a['status']=='DESCRIPTIVE_INCONCLUSIVE'
    assert a==s.moving_block([0.0]*40,20)
    b=s.moving_block([1.0]*400,20)
    assert b['ci95']==[1.0,1.0] and b['status']=='DESCRIPTIVE_INCONCLUSIVE'
    assert 'WITHHELD_SUPPORT:zero_bootstrap_variability' in b['withheld_reasons']
    assert s.moving_block([None]*10,20)['ci95'] is None


def test_shared_donor_inference_inconclusive_and_graph_retained():
    inputs,m=sample(('flat','flat','bull','bull'));z=x.inventory(inputs,m)
    out=s.inference(z['days'],z['matches'],'validation')
    assert out['R1_dependence_unresolved'] and out['reused_donors']
    assert out['dependency_alternate']['components']==1
    assert out['family_status']=='INCONCLUSIVE' and out['holm_two_sided_adjusted']['R1'] is None


def test_r4_training_only_and_overnight_exclusion():
    inputs,m=sample(('flat',)*22,overnight=True);z=q.evaluate(inputs,m)
    preds=[a for a in z['rows'] if a['status']=='predicted_exploratory']
    assert len(preds)==2
    assert preds[0]['target_points']==2 and preds[0]['predictions']=={'ridge_alpha10':2.0,'prior20_median':2.0,'realized_range_ols':2.0}
    assert all(t<preds[0]['date'] for t in preds[0]['training_dates'])
    inputs,m=sample();assert q.evaluate(inputs,m)['missing_overnight_dates']==3


def test_artifact_determinism_and_tamper_and_cli(tmp_path):
    inputs,m=sample();a=x.make_result(inputs,m);b=x.make_result(inputs,m)
    assert a['calculation_id']==b['calculation_id'];x.verify_result(inputs,a)
    a['result']['events'][0]['side']=-1
    with pytest.raises(ValueError):x.verify_result(inputs,a)
    for n,obj in [('dataset',inputs[0]),('manifest',m)]: (tmp_path/f'{n}.json').write_text(json.dumps(obj))
    root=Path(__file__).resolve().parents[1];base=[sys.executable,str(root/'tools/research.py')]
    run=subprocess.run(base+['r001','--dataset',str(tmp_path/'dataset.json'),'--manifest',str(tmp_path/'manifest.json'),'--output',str(tmp_path/'result.json')],capture_output=True)
    assert run.returncode==0,run.stderr
    run=subprocess.run(base+['verify-r001','--dataset',str(tmp_path/'dataset.json'),'--result',str(tmp_path/'result.json')],capture_output=True)
    assert run.returncode==0,run.stderr


def test_multi_contract_day_mapping_no_splice_and_partition_reporting():
    aa,ma=sample(('flat',),start='2025-09-01');bb,mb=sample(('bull',),start='2025-09-02')
    b=bb[0];b=r.make_dataset(bytes.fromhex(b['source_hex']),dict(b['metadata'],contract='NQH26'))
    old=bb[0]['dataset_id'];new=b['dataset_id'];m=copy.deepcopy(ma);m['end_date']='2025-09-02'
    row=mb['days'][0];row['dataset_id']=new;m['days'].append(row)
    m['contracts'][new]=dict(contract='NQH26',last_trade='2026-03-20T13:30:00Z',source='SYNTHETIC')
    z=x.inventory([aa[0],b],m)
    assert z['matches'][0]['donors'][0]['contract']=='NQZ25'
    assert z['events'][0]['contract']=='NQH26'
    assert z['events'][0]['labels']['15']==0


def test_fixed_signal_uses_close_1015_vs_1010():
    inputs,m=sample(('flat',));lines=bytes.fromhex(inputs[0]['source_hex']).decode().splitlines()
    for i,line in enumerate(lines):
        if line.startswith(f.local(date(2025,9,1),'10:10').isoformat()):lines[i]=line.split(',')[0]+',102,103,101,102,10'
    ii,mm=replace_dataset(inputs,m,('\n'.join(lines)+'\n').encode())
    c=x.inventory(ii,mm)['controls'][0]
    assert c['side']==1 and c['labels']['15']==-8


def test_volatility_excludes_A_and_newer_bars():
    from dataclasses import replace
    inputs,m=sample();bars={b.start:b for b in r.verify_dataset(inputs[0])};stamp=f.local(date(2025,9,1),'10:05')
    before=x.pre_a_volatility(bars,stamp);a=stamp-3*x.FIVE;bars[a]=replace(bars[a],high=Decimal(999))
    assert x.pre_a_volatility(bars,stamp)==before


def test_matching_volatility_caliper_and_rejection():
    inputs,m=sample(('flat','bull'));lines=bytes.fromhex(inputs[0]['source_hex']).decode().splitlines()
    for i,line in enumerate(lines):
        if line.startswith('2025-09-01'):lineparts=line.split(',');lineparts[2:4]=['120','80'];lines[i]=','.join(lineparts)
    ii,mm=replace_dataset(inputs,m,('\n'.join(lines)+'\n').encode())
    assert x.inventory(ii,mm)['matches'][0]['status']=='unmatched'


def test_R3_does_not_select_best_later_outcome_and_no_second_zero():
    inputs,m=sample(('flat',));lines=bytes.fromhex(inputs[0]['source_hex']).decode().splitlines()
    # Gap only at last eligible formation, no second event before deadline.
    for i,line in enumerate(lines):
        if line.startswith(f.local(date(2025,9,1),'10:50').isoformat()):lines[i]=line.split(',')[0]+',104,105,103,104,10'
    ii,mm=replace_dataset(inputs,m,('\n'.join(lines)+'\n').encode());z=x.inventory(ii,mm)
    assert len(z['events'])==1 and z['events'][0]['clock']=='10:55'
    assert z['days'][0]['policies']['15']=={'first':-16.0,'second':0.0}
    assert x.policy_summary(z['days'],z['matches'])['R3_first_minus_second_ticks']==-16


def test_R4_current_target_mutation_cannot_change_forecast():
    inputs,m=sample(('flat',)*21,overnight=True);a=q.evaluate(inputs,m);last=m['end_date'];lines=bytes.fromhex(inputs[0]['source_hex']).decode().splitlines()
    target=f.local(date.fromisoformat(last),'10:00').isoformat()
    for i,line in enumerate(lines):
        if line.startswith(target):lines[i]=line.split(',')[0]+',100,200,0,100,10'
    ii,mm=replace_dataset(inputs,m,('\n'.join(lines)+'\n').encode());b=q.evaluate(ii,mm)
    ar=a['rows'][-1];br=b['rows'][-1]
    assert ar['predictions']==br['predictions'] and ar['training_model']==br['training_model']
    assert ar['target_points']!=br['target_points']


def test_R4_artifact_reproducible():
    inputs,m=sample();a=x.make_result(inputs,m,'R4');x.verify_result(inputs,a)
    assert a['result']['status']=='EXPLORATORY_NOT_CONFIRMATORY'


def test_off_grid_data_fails_before_qa_or_labels():
    inputs,m=sample();raw=bytes.fromhex(inputs[0]['source_hex']).replace(b',101,99,',b',101.1,99,',1)
    ii,mm=replace_dataset(inputs,m,raw)
    with pytest.raises(ValueError,match='grid'):x.qa(ii,mm)


def test_reports_show_null_missing_and_no_edge():
    inputs,m=sample()
    text=x.report_text(x.make_result(inputs,m))
    assert 'INCONCLUSIVE' in text and 'not fills' in text
    assert 'MAE in NQ points' in x.report_text(x.make_result(inputs,m,'R4'))


def test_known_public_qa_exposure_cannot_be_hidden_from_holdout():
    inputs,m=sample(('flat',),start='2026-11-16')
    m['days'][0]['partition']='holdout'
    with pytest.raises(ValueError,match='Previously exposed'):x.qa(inputs,m)


def test_DST_and_missing_horizon():
    assert f.local(date(2025,1,6),'10:05').hour==15
    assert f.local(date(2025,7,7),'10:05').hour==14
    inputs,m=sample();_,indexed,days,_=x.prepare(inputs,m)
    bs=indexed[inputs[0]['dataset_id']];stamp=f.local(date(2025,9,1),'10:05')
    del bs[stamp]
    assert x.label(bs,stamp,1,Decimal(100),15,days[0])==(None,'missing_horizon')


def test_ridge_and_OLS_independent_linear_example():
    # One varying standardized feature; ridge shrink n/(n+alpha), intercept unpenalized.
    train=[{'features':[0,0,0,float(i)],'target_points':2+3*i} for i in range(20)]
    pred,model=q.predict(train,[0,0,0,20])
    assert pred['realized_range_ols']==pytest.approx(62)
    assert pred['ridge_alpha10']==pytest.approx(30.5+3*(20/30)*10.5)
    assert pred['prior20_median']==30.5


def test_public_sample_adapter_QA_and_DST_rejection(tmp_path):
    import importlib.util,zipfile
    spec=importlib.util.spec_from_file_location('sample_qa',Path(__file__).resolve().parents[1]/'tools/research_sample_qa.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    def archive(stamp):
        p=tmp_path/'sample.zip'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('NQ_5min_sample.csv','timestamp,open,high,low,close,volume\n'+stamp+',100,101,99,100,10\n')
            z.writestr('_readme_documentation.txt','Synthetic test only')
        return p
    report=module.inspect(archive('2025-09-01 10:00:00'))
    assert report['raw_contract_readiness']=='REJECTED' and report['quarter_tick_violations']==0
    for stamp in ['2025-11-02 01:30:00','2025-03-09 02:30:00']:
        with pytest.raises(ValueError,match='Ambiguous'):module.inspect(archive(stamp))
