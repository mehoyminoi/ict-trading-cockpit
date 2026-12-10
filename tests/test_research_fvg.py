"""Synthetic timing, calendar coverage, cohort selection, provider and CLI verification."""
import copy
import csv
from datetime import date, timedelta
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest
from ict_cockpit.analysis import research, research_fvg as f, research_databento as db

ROOT = Path(__file__).resolve().parents[1]


def fixture(day='2024-03-11', flat=False, drop=(), reverse=False):
    day = date.fromisoformat(day)
    times = [f.local(day,'09:45')+i*f.FIVE for i in range(24)]
    lines=['timestamp,open,high,low,close,volume']
    for i,t in enumerate(times):
        if i in drop: continue
        p=100 if flat else 100+(-1 if reverse else 1)*i*2
        lines.append(f'{t.isoformat()},{p},{p+1},{p-1},{p},10')
    m=dict(instrument='NQ',contract='NQH24',adjustment='unadjusted',source='SYNTHETIC',
           retrieved_at='2026-12-03T00:00:00Z',timestamp_semantics='bar_open',
           interval_seconds=300,price_unit='index_points',coverage_note='INVENTED')
    d=dict(id='synthetic-r001',revision='1',question='Synthetic mechanics only',selection_rule='All plus first flags; no matching',
           engine=f.REVISION,partition='exploratory',sample_start=f.local(day,'00:00').isoformat(),
           sample_end=f.local(day,'18:00').isoformat(),horizon_bars=3,
           window_basis='third_close_[10:00,11:00)_NY',reference_basis='third_close_descriptive_not_fill',
           contract_expiry='2024-03-15',roll_policy='single_contract_no_splice',
           calendar=dict(source='SYNTHETIC calendar; not exchange facts',retrieved_at='2026-12-03T00:00:00Z',status='synthetic',
             days=[dict(date=str(day),status='open',open=f.local(day-timedelta(days=1),'18:00').isoformat(),
                        close=f.local(day,'17:00').isoformat(),contract='NQH24')]))
    return research.make_dataset(('\n'.join(lines)+'\n').encode(),m),d


def test_hand_oracle_all_and_first_and_control():
    b,d=fixture(); r=f.evaluate(b,d)
    events=[x for x in r['rows'] if x['kind']=='fvg']
    assert len(events)==12 and sum(x['first_overall'] for x in events)==1
    assert sum(x['first_direction'] for x in events)==1
    assert events[0]['event_time_utc']=='2024-03-11T14:00:00+00:00'
    assert events[-1]['event_time_utc']=='2024-03-11T14:55:00+00:00'
    assert events[0]['gap_points']=='2' and events[0]['signed_displacement_points']=='6'
    assert events[0]['normalized_displacement']=='3'
    assert events[0]['reference_price']=='104' and not events[0]['reference_is_fill']
    assert len([x for x in r['rows'] if x['kind']=='fixed_momentum'])==2
    assert r['summary']['eligible_fvg_events']==12


def test_bearish_and_negative_outcome():
    b,d=fixture(reverse=True)
    events=[x for x in f.evaluate(b,d)['rows'] if x['kind']=='fvg']
    assert events[0]['direction']==-1 and events[0]['signed_displacement_points']=='6'
    b,d=fixture()
    raw=bytes.fromhex(b['source_hex']).replace(b',110,111,109,110,10', b',90,91,89,90,10')
    changed=research.make_dataset(raw,b['metadata'])
    assert next(x for x in f.evaluate(changed,d)['rows'] if x['kind']=='fvg')['signed_displacement_points']=='-14'


def test_no_signal_missing_closed_unknown_separate():
    b,d=fixture(flat=True)
    assert f.evaluate(b,d)['days'][0]['status']=='eligible_no_event'
    b,d=fixture(flat=True,drop=(1,))
    r=f.evaluate(b,d)
    assert r['days'][0]['status']=='excluded_missing_detection'
    assert r['days'][0]['event_count'] is None and r['summary']['eligible_days']==0
    for state in ('closed','unknown'):
        d['calendar']['days'][0].update(status=state,open=None,close=None)
        r=f.evaluate(b,d)
        assert r['days'][0]['status']==state and not r['rows']


def test_missing_future_does_not_select_next_winner():
    b,d=fixture(drop=(14,))
    d['horizon_bars']=15
    events=[x for x in f.evaluate(b,d)['rows'] if x['kind']=='fvg']
    assert events[0]['first_overall'] and events[0]['outcome_status']=='missing_outcome'
    assert sum(x['first_overall'] for x in events)==1


def test_future_mutation_does_not_change_known_event_fields():
    b,d=fixture(); before=f.evaluate(b,d)['rows'][:3]
    raw=bytes.fromhex(b['source_hex']).replace(b',110,111,109,110,10',b',90,91,89,90,10')
    after=f.evaluate(research.make_dataset(raw,b['metadata']),d)['rows'][:3]
    known=('event_time_utc','direction','gap_points','first_overall','known_three_bar_mean_range')
    assert [{k:x[k] for k in known} for x in before]==[{k:x[k] for k in known} for x in after]


def test_partition_and_early_close_censor_outcome_not_event():
    b,d=fixture(); d['sample_end']=f.local(date(2024,3,11),'11:00').isoformat()
    r=f.evaluate(b,d)
    assert r['days'][0]['status']=='eligible'
    assert r['rows'][-1]['outcome_status']=='censored_partition'
    b,d=fixture();d['calendar']['days'][0]['close']=f.local(date(2024,3,11),'11:00').isoformat()
    assert f.evaluate(b,d)['rows'][-1]['outcome_status']=='censored_session'
    d['calendar']['days'][0]['close']=f.local(date(2024,3,11),'10:30').isoformat()
    assert f.evaluate(b,d)['days'][0]['status']=='excluded_session_or_partition'


@pytest.mark.parametrize('day,hour',[('2024-03-08',15),('2024-03-11',14),('2024-11-01',14),('2024-11-04',15)])
def test_dst(day,hour):
    b,d=fixture(day);d['contract_expiry']='2024-12-31'
    assert research.instant(f.evaluate(b,d)['rows'][0]['event_time_utc']).hour==hour


@pytest.mark.parametrize('field,value',[('window_basis','bar_open'),('horizon_bars',True),('horizon_bars',0),
    ('horizon_bars',289),('reference_basis','next_open_fill'),('contract_expiry','2024-03-01'),
    ('roll_policy','back_adjust'),('partition','unseen_guaranteed')])
def test_reject_bad_definition(field,value):
    b,d=fixture();d[field]=value
    with pytest.raises(ValueError):f.evaluate(b,d)


def test_calendar_omission_contract_and_partition_errors():
    b,d=fixture()
    d['sample_end']=f.local(date(2024,3,12),'18:00').isoformat()
    with pytest.raises(ValueError):f.evaluate(b,d)
    b,d=fixture();d['calendar']['days'][0]['contract']='NQM24'
    with pytest.raises(ValueError):f.evaluate(b,d)


@pytest.mark.parametrize('field,value',[('contract','NQ1!'),('instrument','MNQ'),('adjustment','ratio_adjusted'),('timestamp_semantics','bar_close')])
def test_bad_data_metadata(field,value):
    b,d=fixture();m=dict(b['metadata']);m[field]=value
    b=research.make_dataset(bytes.fromhex(b['source_hex']),m)
    with pytest.raises(ValueError):f.evaluate(b,d)


def test_tick_minimum_and_zero_gap():
    from dataclasses import replace
    b,d=fixture();bars=research.verify_dataset(b); a=bars[0]
    assert f.classify(a,replace(a,low=a.high))[0]==0
    assert f.classify(a,replace(a,low=a.high+f.TICK))[0]==1
    raw=bytes.fromhex(b['source_hex']).replace(b',100,101,99,100,10',b',100,101.1,99,100,10')
    with pytest.raises(ValueError):f.evaluate(research.make_dataset(raw,b['metadata']),d)


def provider(drop=()):
    out=io.StringIO();w=csv.writer(out,lineterminator='\n');w.writerow(db.CSV_FIELDS)
    for i in range(10):
        if i not in drop:w.writerow([f'2024-03-11T13:{45+i}:00Z',33,1,123,'100.00','101.00','99.00',f'{100+i%2}.00',10,'NQH24'])
    return out.getvalue().encode(),dict(contract='NQH24',instrument_id='123',publisher_id='1',
        retrieved_at='2026-12-03T00:00:00Z',source_reference='SYNTHETIC pretty CSV',license_basis='INVENTED')


def test_provider_raw_reproduction_aggregation_and_partial():
    raw,m=provider();a=db.ingest(raw,m)
    assert bytes.fromhex(a['source_hex'])==raw
    bars=research.verify_dataset(db.verify(a))
    assert len(bars)==2 and str(bars[0].volume)=='50' and str(bars[0].close)=='100.00'
    raw,m=provider(drop=(2,));a=db.ingest(raw,m)
    assert len(research.verify_dataset(a['dataset']))==1
    assert a['omitted_partial_buckets']==[{'start':'2024-03-11T13:45:00+00:00','present_minutes':4}]
    a['minute_rows']=100
    with pytest.raises(ValueError):db.verify(a)


@pytest.mark.parametrize('old,new',[(b'NQH24',b'NQM24'),(b',33,',b',34,'),(b'100.00',b'100000000000'),
    (b'101.00',b'101.1'),(b'T13:45:00Z',b'T13:45:00'),(b',123,',b',124,')])
def test_provider_rejects_ambiguous_encoding_and_identity(old,new):
    raw,m=provider()
    with pytest.raises(ValueError):db.ingest(raw.replace(old,new,1),m)


def test_deterministic_calculation_and_tamper():
    b,d=fixture();a=f.make_result(b,d);z=f.make_result(b,d)
    assert a['calculation_id']==z['calculation_id']
    assert research.canonical(a['result'])==research.canonical(z['result'])
    f.verify_result(b,a)
    a['result']['rows'][0]['direction']=-1
    with pytest.raises(ValueError):f.verify_result(b,a)


def test_actual_cli_and_exclusive_output(tmp_path):
    b,d=fixture()
    for name,obj in [('dataset',b),('definition',d)]:
        (tmp_path/f'{name}.json').write_text(json.dumps(obj))
    base=[sys.executable,str(ROOT/'tools/research.py')]
    args=['fvg','--dataset',str(tmp_path/'dataset.json'),'--definition',str(tmp_path/'definition.json'),'--output',str(tmp_path/'out.json')]
    assert subprocess.run(base+args,capture_output=True).returncode==0
    assert subprocess.run(base+args,capture_output=True).returncode==2
    run=subprocess.run(base+['verify-fvg','--dataset',str(tmp_path/'dataset.json'),'--result',str(tmp_path/'out.json')],capture_output=True)
    assert run.returncode==0,run.stderr


def test_full_provider_cli_to_inventory(tmp_path):
    b,d=fixture();five=research.verify_dataset(b)
    out=io.StringIO();w=csv.writer(out,lineterminator='\n');w.writerow(db.CSV_FIELDS)
    for bar in five:
        for minute in range(5):
            w.writerow([(bar.start+timedelta(minutes=minute)).isoformat(),33,1,123,
                        *[f'{v:.2f}' for v in (bar.open,bar.high,bar.low,bar.close)],2,'NQH24'])
    raw,m=provider()
    (tmp_path/'raw.csv').write_text(out.getvalue())
    (tmp_path/'manifest.json').write_text(json.dumps(m))
    (tmp_path/'definition.json').write_text(json.dumps(d))
    base=[sys.executable,str(ROOT/'tools/research.py')]
    jobs=[['ingest-databento','--csv',str(tmp_path/'raw.csv'),'--manifest',str(tmp_path/'manifest.json'),'--output',str(tmp_path/'dataset.json')],
          ['fvg','--dataset',str(tmp_path/'dataset.json'),'--definition',str(tmp_path/'definition.json'),'--output',str(tmp_path/'result.json')],
          ['verify-fvg','--dataset',str(tmp_path/'dataset.json'),'--result',str(tmp_path/'result.json')]]
    for args in jobs:
        run=subprocess.run(base+args,capture_output=True)
        assert run.returncode==0,run.stderr
    result=json.loads((tmp_path/'result.json').read_text())
    assert result['result']['summary']['eligible_fvg_events']==12


def test_provider_duplicate_unsorted_partial_empty_and_volume():
    raw,m=provider();lines=raw.splitlines(keepends=True)
    variants=[b''.join(lines+[lines[-1]]),b''.join([lines[0],lines[2],lines[1]]),
              b''.join(lines[:4]),raw.replace(b',10,NQ',b',10.5,NQ',1)]
    for bad in variants:
        with pytest.raises(ValueError):db.ingest(bad,m)


def test_calendar_weekend_enumeration_and_missing_whole_day():
    b,d=fixture('2024-03-08');d['sample_end']=f.local(date(2024,3,12),'00:00').isoformat()
    for day in (date(2024,3,9),date(2024,3,10)):
        d['calendar']['days'].append(dict(date=str(day),status='closed',open=None,close=None,contract='NQH24'))
    _,monday=fixture('2024-03-11')
    d['calendar']['days'].extend(monday['calendar']['days'])
    r=f.evaluate(b,d)
    assert [x['status'] for x in r['days']]==['eligible','closed','closed','excluded_missing_detection']
    assert len(r['days'][-1]['missing_detection_bars'])==14


@pytest.mark.parametrize('provider_input',[False,True])
def test_nanosecond_timestamp_is_not_silently_truncated(provider_input):
    if provider_input:
        raw,m=provider()
        with pytest.raises(ValueError):
            db.ingest(raw.replace(b'13:45:00Z',b'13:45:00.000000001Z'),m)
    else:
        b,d=fixture()
        raw=bytes.fromhex(b['source_hex']).replace(b'13:45:00+',b'13:45:00.000000001+')
        with pytest.raises(ValueError):
            f.evaluate(research.make_dataset(raw,b['metadata']),d)
