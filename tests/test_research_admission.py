import copy,json,importlib.util
from datetime import date,timedelta
import pytest
from ict_cockpit.analysis import research_source_readiness as q,research_r001 as engine
from test_research_r001 import sample

CASES=json.loads((q.ADMISSION_DIR/'SYNTHETIC_ACCEPTANCE_CASES.json').read_text())
@pytest.mark.parametrize('case',CASES,ids=lambda c:c['id'])
def test_frozen_cases(case):
 assert q.admission_classify(case['input'])['primary_status']==case['expected_primary_status']

def test_roll_every_date_against_independent_oracle():
 spec=importlib.util.spec_from_file_location('oracle',q.ADMISSION_DIR/'reference_oracle.py');oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
 d=date(2020,1,1)
 while d<=date(2025,12,31):
  assert q.admission_contract(str(d))==oracle.contract_for_ny_date(d);d+=timedelta(days=1)
 assert q.admission_contract('2026-06-15')=='NQU26'

def status(t,state='Y',action=None):
 return dict(ts_event=t,ts_recv=t,instrument_id='1',publisher_id='1',is_trading=state,action=action or ('7' if state=='Y' else '8'))

def intervals(rows,**kw):
 return q.admission_status_intervals(rows,'2024-03-04T13:45:00Z','2024-03-04T16:30:00Z',instrument_id='1',publisher_id='1',initial_verified=True,stream_verified=True,**kw)

def test_half_open_status_and_event_time():
 base=[status('2024-03-04T13:00:00Z','N'),status('2024-03-04T13:45:00Z'),status('2024-03-04T16:30:00Z','N')]
 assert intervals(base)['status']=='Y'
 base.insert(2,status('2024-03-04T14:00:00Z','N'))
 base.insert(3,status('2024-03-04T14:00:00.000000001Z'))
 assert intervals(base)['interruption_overlap']
 base[2]['ts_recv']='2024-03-04T17:00:00Z'
 assert intervals(base)['interruption_overlap'] # later receipt does not relocate halt

def test_ambiguous_conflicts_and_missing_initial():
 assert intervals([])['status']=='unknown'
 assert intervals([status('2024-03-04T13:00:00Z'),status('2024-03-04T13:00:00Z','N')])['status']=='unknown'
 assert intervals([status('2024-03-04T13:00:00Z','Y','8')])['status']=='unknown'
 assert intervals([status('2024-03-04T13:00:00Z','~','7')])['status']=='unknown'
 x=status('2024-03-04T13:00:00Z');x['ts_recv']='2024-03-04T12:59:59Z'
 assert intervals([x])['status']=='unknown'
 with pytest.raises(ValueError,match='identity'):intervals([{**x,'instrument_id':'2'}])

def test_manifest_conservation_evidence_and_tampering():
 gates=copy.deepcopy(CASES[0]['input'])
 row=dict(date='2024-03-04',contract='NQH24',gates=gates,evidence={k:'fixture' for k in ('calendar','definition','price_qa','status','inheritance')})
 a=q.admission_manifest([row],{'fixture':'a'*64})
 assert a['admitted_dates']==1 and sum(a['counts'].values())==1
 assert q.verify_admission(a)==a
 changed=copy.deepcopy(a);changed['days'][0]['primary_status']='WEEKEND'
 with pytest.raises(ValueError):q.verify_admission(changed)
 row['gates']['vendor']='degraded_cleared'
 with pytest.raises(ValueError,match='clearance'):q.admission_manifest([row],{'fixture':'a'*64})
 assert q.admission_classify({})['primary_status']=='UNRESOLVED_CALENDAR'
 assert len(q.admission_classify({})['reason_flags'])>1
 with pytest.raises(ValueError):q.admission_classify({'bars_complete':'yes'})

def test_nonadmitted_day_never_reaches_events():
 inputs,manifest=sample(start='2025-10-01')
 rows=[]
 for d in manifest['days']:
  gates=copy.deepcopy(CASES[0]['input']);gates['calendar']='unknown'
  rows.append(dict(date=d['date'],contract=q.admission_contract(d['date']),dataset_id=d['dataset_id'],
   dataset_source_sha256=inputs[0]['source_sha256'],gates=gates,
   evidence={k:'synthetic' for k in ('definition','price_qa','status','inheritance')}))
 manifest['admission_v1_2']=q.admission_manifest(rows,{'synthetic':'a'*64})
 result=engine.qa(inputs,manifest)
 assert all(d['reason']=='sample_admission_v1_2' for d in result['days'])
 assert engine.evaluate(inputs,manifest)['events']==[]


def test_null_admission_cannot_silently_use_legacy_path():
 inputs,manifest=sample();manifest['admission_v1_2']=None
 with pytest.raises(ValueError,match='null'):engine.qa(inputs,manifest)


def test_secondary_faults_survive_primary_calendar_block():
 g=copy.deepcopy(CASES[0]['input']);g.update(calendar='unknown',interruption_overlap=True,vendor='degraded',bars_complete=False)
 result=q.admission_classify(g)
 assert result['primary_status']=='UNRESOLVED_CALENDAR'
 assert {'EXCLUDED_BAR_QA','EXCLUDED_INTERRUPTED','UNRESOLVED_VENDOR'}<=set(result['reason_flags'])


def test_weekends_remain_regular_closures_for_dependence():
 inputs,manifest=sample(start='2025-10-03');rows=[]
 for d in manifest['days']:
  g=copy.deepcopy(CASES[0]['input']);g['calendar']='weekend' if date.fromisoformat(d['date']).weekday()>=5 else 'unknown'
  rows.append(dict(date=d['date'],contract=q.admission_contract(d['date']),dataset_id=d['dataset_id'],dataset_source_sha256=inputs[0]['source_sha256'],gates=g,evidence={k:'synthetic' for k in ('definition','price_qa','status','inheritance')}))
 manifest['admission_v1_2']=q.admission_manifest(rows,{'synthetic':'a'*64})
 days=engine.qa(inputs,manifest)['days']
 assert sum(d['reason']=='exchange_closed' for d in days)==2
 assert sum(d['reason']=='sample_admission_v1_2' for d in days)==3


def calendar_record(kind='nontrading_interval',start='2025-01-09T08:30:00-06:00',end='2025-01-09T17:00:00-06:00'):
 return dict(format='ict-reviewed-calendar-v1',revision='synthetic',sources={'s':dict(authority='CME',url='https://example.invalid/synthetic',document_revision='fixture',review_basis='synthetic test')},entries=[dict(date='2025-01-09',product='NQ',venue='CME_GLOBEX',source_id='s',kind=kind,start=start,end=end)])


def test_calendar_specific_early_close_and_unknown_dates():
 registry=calendar_record()
 result=q.calendar_evidence(registry,'2025-01-09')
 assert result['calendar']=='short_window'
 assert result['evidence']['source']['document_revision']=='fixture'
 assert q.calendar_evidence(registry,'2025-01-10')['calendar']=='unknown'
 assert q.calendar_evidence(calendar_record(start='2025-01-09T10:30:00-06:00'),'2025-01-09')['calendar']=='unknown' # 11:30 boundary alone proves no coverage
 assert q.calendar_evidence(calendar_record('complete_session','2025-01-08T17:00:00-06:00','2025-01-09T10:30:00-06:00'),'2025-01-09')['calendar']=='unknown' # Full coverage now requires a v1.2.1 receipt


@pytest.mark.parametrize('mutation',['duplicate','wrong_product','wrong_venue','missing_source','naive_time'])
def test_calendar_registry_fails_closed(mutation):
 c=calendar_record()
 if mutation=='duplicate':c['entries']*=2
 elif mutation=='wrong_product':c['entries'][0]['product']='ES'
 elif mutation=='wrong_venue':c['entries'][0]['venue']='CLEARPORT'
 elif mutation=='missing_source':c['sources']={}
 else:c['entries'][0]['start']='2025-01-09T08:30:00'
 with pytest.raises(ValueError):q.calendar_evidence(c,'2025-01-09')


def test_daily_reference_snapshot_health_and_inheritance():
 ident=dict(symbol='NQH4',instrument_id='1',publisher_id='1')
 definition=dict(instrument_id='1',publisher_id='1',ts_recv='2024-03-04T00:00:00Z',ts_event='2024-03-03T20:00:00Z',raw_symbol='NQH4',security_update_action='A',instrument_class='F',security_type='FUT',min_price_increment='0.25',activation='2023-01-01T00:00:00Z',expiration='2024-03-15T13:30:00Z')
 ss=[{**status('2024-03-03T23:00:00Z'),'ts_recv':'2024-03-04T00:00:00Z'},status('2024-03-04T22:00:00Z','N')]
 cond={s:{'2024-03-03':'degraded','2024-03-04':'available'} for s in ('definition','status')}
 bounds={s:dict(start=0,end=2*10**18) for s in cond}
 def check(ds,st,c=cond):return q.verify_daily_reference_state(ds,st,'2024-03-04',ident,c,bounds)
 good=check([definition],ss)
 assert good['inherited_verified'] and good['status']['status']=='Y'
 assert not check([],ss)['inherited_verified']
 assert not check([definition],ss[1:])['inherited_verified']
 bad=copy.deepcopy(cond);bad['status']['2024-03-04']='degraded'
 assert check([definition],ss,bad)['status']['status']=='unknown'
 halted=ss+[status('2024-03-04T14:00:00Z','N'),status('2024-03-04T14:00:01Z')]
 assert check([definition],halted)['status']['interruption_overlap']
