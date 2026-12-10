"""Synthetic reference data; never reads licensed pilot files."""
import copy,csv,io,json,zipfile
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from pathlib import Path
import subprocess,sys
import pytest
from ict_cockpit.analysis import research_metadata as m,research_pilot as p,research_r001 as r
from test_research_pilot import source_zip


def row(stamp,action,state,reason='1',recv=None):
 return dict(ts_recv=recv or stamp,ts_event=stamp,rtype='18',publisher_id='1',instrument_id='750',symbol='NQH4',action=action,reason=reason,trading_event='0',is_trading=state)


def fixtures(tmp_path):
 price,expected=source_zip(tmp_path);receipt,_=p.assess(price,expected);key=receipt['dataset']['dataset_id']
 manifest=dict(id='synthetic',revision='1',start_date='2024-03-04',end_date='2024-03-04',source_basis='SYNTHETIC',roll_policy='explicit_day_contract_map_no_intraday_roll',contracts={key:dict(contract='NQH4',last_trade='2024-03-15T13:30:00Z',source='SYNTHETIC provisional')},days=[dict(date='2024-03-04',dataset_id=key,calendar_status='unknown',calendar_source='unknown',open='2024-03-03T23:00:00Z',close='2024-03-04T22:00:00Z',partition='validation',quality_exclusion=None)],exposure=[],unlock=None)
 definitions=[dict(ts_recv='2024-03-01T00:00:00Z',ts_event='2024-02-25T12:00:00Z',rtype='19',publisher_id='1',instrument_id='750',symbol='NQH4',raw_symbol='NQH4',instrument_class='F',security_type='FUT',security_update_action='A',min_price_increment='0.25',expiration='2024-03-15T13:30:00Z')]
 statuses=[row('2024-03-03T23:00:00Z','7','Y',recv='2024-03-03T23:00:00.01Z'),row('2024-03-03T23:00:00Z','7','Y',recv='2024-03-04T00:00:00Z'),row('2024-03-04T22:00:00Z','12','N',recv='2024-03-04T22:00:00.01Z')]
 return receipt,manifest,definitions,statuses


def pack(tmp_path,schema,rows,mutation=None):
 text=io.StringIO();w=csv.DictWriter(text,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
 meta=dict(query=dict(dataset='GLBX.MDP3',schema=schema,symbols=['NQ.FUT'],stype_in='parent',stype_out='instrument_id',limit=None,start=1709251200000000000,end=1709942400000000000),customizations=dict.fromkeys(('pretty_px','pretty_ts','map_symbols','split_symbols'),True))
 conditions=[dict(date=f'2024-03-{i:02}',condition='available') for i in range(1,9)]
 if mutation=='query':meta['query']['symbols']=['ES.FUT']
 if mutation=='format':meta['customizations']['pretty_ts']=False
 if mutation=='coverage':meta['query']['end']=1709570000000000000
 if mutation=='condition':conditions[3]['condition']='degraded'
 members={f'synthetic.{schema}.NQH4.csv':text.getvalue().encode(),'metadata.json':json.dumps(meta).encode(),'condition.json':json.dumps(conditions).encode()}
 index=[dict(filename=n,size=len(b),hash='sha256:'+sha256(b).hexdigest(),urls={'https':'DO_NOT_LEAK_URL'}) for n,b in members.items()]
 if mutation=='duplicate_manifest':index.append(index[0])
 members['manifest.json']=json.dumps(dict(files=index)).encode()
 if mutation=='tamper':members['condition.json']+=b' '
 if mutation=='unmanifested':members['extra']=b'unknown'
 path=tmp_path/(schema+'.zip')
 with zipfile.ZipFile(path,'w') as z:
  for n,b in members.items():z.writestr(n,b)
 return path


def test_integrated_readiness_and_no_mutation_or_labels(tmp_path,monkeypatch):
 receipt,manifest,defs,status=fixtures(tmp_path);original=copy.deepcopy(manifest)
 for name in ('inventory','label','make_result'):
  monkeypatch.setattr(r,name,lambda *a,**k:pytest.fail('QA must not access experiments'))
 d=pack(tmp_path,'definition',defs);s=pack(tmp_path,'status',status)
 updated,a=m.assess(d,s,receipt,manifest)
 assert manifest==original and updated['days'][0]['calendar_status']=='verified_open'
 assert updated['exposure'][0]['classification']=='qa'
 assert a['engine_qa']['exclusions']=={} and a['engine_qa']['label_access']=='NOT_RUN'
 assert a['sessions'][0]['status_records']==3 and a['sessions'][0]['transition_records']==2
 assert 'DO_NOT_LEAK_URL' not in json.dumps(a)
 assert m.assess(d,s,receipt,manifest)==(updated,a)


@pytest.mark.parametrize('kind',['missing_open','missing_close','snapshot_only','halt','unknown','conflicting_close','identity','wrong_type','order','future','bad_tick','expiry','no_prior_definition','holdout','condition','query','format','coverage','tamper','unmanifested','duplicate_manifest'])
def test_fail_closed(tmp_path,kind):
 receipt,manifest,defs,status=fixtures(tmp_path)
 if kind=='missing_open':status=status[2:]
 if kind=='missing_close':status=status[:2]
 if kind=='snapshot_only':status=status[1:]
 if kind in ('halt','unknown'):status.insert(2,row('2024-03-04T15:00:00Z','8','N' if kind=='halt' else '~',reason='3'))
 if kind=='conflicting_close':status[-1]['is_trading']='Y'
 if kind=='identity':status[0]['instrument_id']='751'
 if kind=='wrong_type':status[0]['rtype']='19'
 if kind=='order':status.reverse()
 if kind=='future':status[0]['ts_event']='2024-03-04T12:00:00Z'
 if kind=='bad_tick':defs[0]['min_price_increment']='0.5'
 if kind=='expiry':defs[0]['expiration']='2024-03-04T12:00:00Z'
 if kind=='no_prior_definition':defs[0]['ts_recv']='2024-03-04T12:00:00Z'
 if kind=='holdout':manifest['days'][0]['partition']='holdout'
 d=pack(tmp_path,'definition',defs);s=pack(tmp_path,'status',status,kind)
 with pytest.raises(ValueError):m.assess(d,s,receipt,manifest)


def test_cli_new_outputs_and_refuses_overwrite(tmp_path):
 receipt,manifest,defs,status=fixtures(tmp_path);d=pack(tmp_path,'definition',defs);s=pack(tmp_path,'status',status)
 i=tmp_path/'ingestion.json';i.write_text(json.dumps(receipt));f=tmp_path/'manifest.json';f.write_text(json.dumps(manifest));out=tmp_path/'out'
 args=[sys.executable,'tools/research_metadata_qa.py','--definition',str(d),'--status',str(s),'--ingestion',str(i),'--manifest',str(f),'--output',str(out)]
 a=subprocess.run(args,capture_output=True,text=True);assert a.returncode==0,a.stderr
 assert 'NOT_RUN' in a.stdout
 original=(out/'reference-QA.json').read_bytes()
 assert subprocess.run(args,capture_output=True).returncode==2
 assert (out/'reference-QA.json').read_bytes()==original


def test_exposure_registry_preserves_prior_and_adds_pilot():
 x=json.loads((r.PROTOCOL_DIR.parent/'known_exposure.json').read_text())
 assert {f'2024-03-{i:02}' for i in range(4,9)}<=set(x['qa_dates'])
 assert '2026-11-15' in x['qa_dates'] and len(x['qa_dates'])==len(set(x['qa_dates']))


def test_explicit_reused_symbol_selection_preserves_source(tmp_path):
 receipt,manifest,defs,status=fixtures(tmp_path)
 other=copy.deepcopy(defs[0]);other.update(instrument_id='999',ts_recv='2024-03-07T00:00:00Z',ts_event='2024-03-07T00:00:00Z',expiration='2034-03-17T13:30:00Z')
 path=pack(tmp_path,'definition',defs+[other]);before=path.read_bytes()
 identity=dict(contract='NQH4',instrument_id='750',publisher_id='1')
 with pytest.raises(ValueError,match='identity mismatch'):m.archive(path,'definition',identity)
 rows,audit=m.archive(path,'definition',identity,allow_symbol_reuse=True)
 assert rows==defs and audit['source_rows']==2 and audit['excluded_instrument_ids']==['999']
 assert audit['excluded_identity_rows']==1 and path.read_bytes()==before
 identity['instrument_id']='888'
 with pytest.raises(ValueError,match='absent'):m.archive(path,'definition',identity,allow_symbol_reuse=True)


def test_reused_identity_overlap_rejected(tmp_path):
 _,_,defs,_=fixtures(tmp_path)
 other=copy.deepcopy(defs[0]);other['instrument_id']='999'
 path=pack(tmp_path,'definition',defs+[other])
 with pytest.raises(ValueError,match='Overlapping'):
  m.archive(path,'definition',dict(contract='NQH4',instrument_id='750',publisher_id='1'),allow_symbol_reuse=True)


def historical_session(day):
 from zoneinfo import ZoneInfo
 local=datetime.fromisoformat(day).replace(tzinfo=ZoneInfo('America/New_York'))
 op=(local-timedelta(days=1)).replace(hour=18).astimezone(timezone.utc)
 cl=local.replace(hour=17).astimezone(timezone.utc)
 b=local.replace(hour=16,minute=15).astimezone(timezone.utc)
 e=local.replace(hour=16,minute=30).astimezone(timezone.utc)
 rows=[row(op.isoformat(),'7','Y'),row(b.isoformat(),'1','N'),row((e-timedelta(seconds=30)).isoformat(),'1','N'),row(e.isoformat(),'7','Y'),row(cl.isoformat(),'12','N')]
 return op,cl,rows


@pytest.mark.parametrize('day',['2020-01-06','2020-07-06','2021-06-25'])
def test_historical_scheduled_break_requires_observed_endpoints(day):
 op,cl,rows=historical_session(day)
 with pytest.raises(ValueError,match='Nontrading'):m.session(rows,op,cl)
 result=m.session(rows,op,cl,historical_nq_break=True)
 assert len(result['scheduled_breaks'])==1
 assert r.r.instant(result['scheduled_breaks'][0]['end'])-r.r.instant(result['scheduled_breaks'][0]['start'])==timedelta(minutes=15)
 for index in (1,3):
  with pytest.raises(ValueError,match='Missing scheduled break'):m.session(rows[:index]+rows[index+1:],op,cl,historical_nq_break=True)


@pytest.mark.parametrize('mutation',['early_halt','unknown_break','unscheduled','missing_break','post_removal'])
def test_scheduled_break_does_not_hide_other_conditions(mutation):
 op,cl,rows=historical_session('2021-06-28' if mutation=='post_removal' else '2020-01-06')
 if mutation=='early_halt':rows.insert(1,row((op+timedelta(hours=3)).isoformat(),'8','N',reason='3'))
 if mutation=='unknown_break':rows[2]['is_trading']='~'
 if mutation=='unscheduled':rows[1]['reason']='3'
 if mutation=='missing_break':rows=rows[:1]+rows[-1:]
 with pytest.raises(ValueError):m.session(rows,op,cl,historical_nq_break=True)


def test_post_removal_continuous_session():
 op,cl,rows=historical_session('2021-06-28')
 assert not m.session(rows[:1]+rows[-1:],op,cl,historical_nq_break=True)['scheduled_breaks']


def test_clock_audit_records_discrepancy_but_blocks_affected_session(tmp_path):
 _,_,_,statuses=fixtures(tmp_path)
 statuses[-1]['ts_recv']='2024-03-04T21:59:59.99Z'
 path=pack(tmp_path,'status',statuses)
 identity=dict(contract='NQH4',instrument_id='750',publisher_id='1')
 with pytest.raises(ValueError,match='clock audit'):m.archive(path,'status',identity)
 rows,audit=m.archive(path,'status',identity,audit_status_clocks=True)
 assert audit['event_after_receive_records']==[dict(instrument_id='750',ts_event=statuses[-1]['ts_event'],ts_recv=statuses[-1]['ts_recv'])]
 with pytest.raises(ValueError,match='clock ordering'):
  m.session(rows,r.r.instant('2024-03-03T23:00:00Z'),r.r.instant('2024-03-04T22:00:00Z'))


def test_research_window_ignores_only_outside_interruptions():
 start=r.r.instant('2024-03-04T13:45:00Z');end=r.r.instant('2024-03-04T16:30:00Z')
 rows=[row('2024-03-04T12:00:00Z','8','N'),row('2024-03-04T13:00:00Z','7','Y'),row('2024-03-04T18:00:00Z','12','N')]
 assert m.window_status(rows,start,end)['in_window_status_records']==0
 for recv in ('2024-03-04T14:00:00Z','2024-03-04T19:00:00Z'):
  bad=rows+[row('2024-03-04T14:00:00Z','8','N',recv=recv)]
  with pytest.raises(ValueError,match='Nontrading'):m.window_status(bad,start,end)


def test_window_known_state_and_nanosecond_availability():
 start=r.r.instant('2024-03-04T13:45:00Z');end=r.r.instant('2024-03-04T16:30:00Z')
 rows=[row('2024-03-04T13:45:00.000000001Z','7','Y',recv='2024-03-04T13:45:00.000000001Z'),row('2024-03-04T18:00:00Z','12','N')]
 with pytest.raises(ValueError,match='No status known'):m.window_status(rows,start,end)
 rows[0]=row('2024-03-04T13:00:00Z','7','Y')
 assert m.window_status(rows,start,end)
 with pytest.raises(ValueError,match='No later'):m.window_status(rows[:1],start,end)
 rows.insert(1,row('2024-03-04T14:00:00.000000001Z','7','Y',recv='2024-03-04T14:00:00.000000000Z'))
 with pytest.raises(ValueError,match='Clock ambiguity'):m.window_status(rows,start,end)
