"""Synthetic end-to-end readiness; no licensed source data or experiment calls."""
import csv,io,json
from pathlib import Path
import pytest
from test_research_metadata import fixtures,pack
from test_research_pilot import source_zip
from ict_cockpit.analysis import research_source_readiness as q,research_r001 as engine


def mapping(**changes):
 row=dict(ny_analysis_date='2024-03-04',partition='validation',candidate_raw_symbol='NQH4',contract_year='2024',contract_month='3',selection_status='PROPOSED_NOT_FROZEN')
 row.update(changes);out=io.StringIO();w=csv.DictWriter(out,fieldnames=row);w.writeheader();w.writerow(row);return out.getvalue().encode()


def sources(tmp_path,missing=False,condition=False):
 _,_,defs,status=fixtures(tmp_path)
 price,_=source_zip(tmp_path,missing=missing)
 return {'definition':pack(tmp_path,'definition',defs),'status':pack(tmp_path,'status',status,'condition' if condition else None),'ohlcv-1m':price}


def test_integrated_structural_report_no_labels_or_prices(tmp_path,monkeypatch):
 for n in ('inventory','label','prepare'):
  monkeypatch.setattr(engine,n,lambda *a,**k:pytest.fail('No experiment/price pipeline permitted'))
 paths=sources(tmp_path);original={s:p.read_bytes() for s,p in paths.items()}
 result=q.assess(paths,mapping())
 assert result['summary']['candidate_readiness_counts']=={'STRUCTURAL_CANDIDATE':1}
 assert not result['research_execution_allowed'] and result['price_validation']=='NOT_RUN'
 assert result['days'][0]['missing_regular_session_minutes']>0 # not required for NYAM coverage
 assert 'SECRET_SIGNED_URL' not in json.dumps(result) and '100.25' not in json.dumps(result)
 assert all(p.read_bytes()==original[s] for s,p in paths.items())
 assert q.assess(paths,mapping())==result


@pytest.mark.parametrize('change',[{'partition':'holdout'},{'ny_analysis_date':'2026-03-04'},{'partition':'development'},{'candidate_raw_symbol':'NQM4'},{'contract_month':'2'},{'selection_status':'ADOPTED'}])
def test_invalid_map_fails_before_opening_sources(change):
 with pytest.raises(ValueError):q.assess({s:Path('/does-not-exist') for s in ('definition','status','ohlcv-1m')},mapping(**change))


@pytest.mark.parametrize('missing,condition,expected',[(True,False,'R001_WINDOW_COVERAGE_GAP'),(False,True,'SOURCE_CONDITION_UNRESOLVED')])
def test_source_shortfalls_are_explicit(tmp_path,missing,condition,expected):
 report=q.assess(sources(tmp_path,missing,condition),mapping())
 assert report['summary']['candidate_readiness_counts']=={expected:1}


def test_integrity_required(tmp_path):
 p,_=source_zip(tmp_path,tamper=True)
 with pytest.raises(ValueError,match='checksum'):q.verify_package(p,'ohlcv-1m')


def test_duplicate_map_date_rejected():
 b=mapping();b+=b.splitlines(keepends=True)[1]
 with pytest.raises(ValueError,match='consecutive'):q.validate_map(b)


@pytest.mark.parametrize('received,expected',[('2024-03-04T15:00:00Z','STRUCTURAL_CANDIDATE'),('2024-03-02T15:00:00Z','CALENDAR_UNRESOLVED')])
def test_activation_revision_uses_only_definition_available_at_open(tmp_path,received,expected):
 _,_,defs,status=fixtures(tmp_path)
 defs[0]['activation']='2024-03-01T00:00:00Z'
 modified={**defs[0],'ts_recv':received,'ts_event':received,'security_update_action':'M','activation':'2024-03-06T00:00:00Z'}
 paths=sources(tmp_path);paths['definition']=pack(tmp_path,'definition',defs+[modified])
 report=q.assess(paths,mapping())
 assert report['summary']['candidate_readiness_counts']=={expected:1}
 assert len(report['summary']['contracts']['NQH4']['modification_records'])==1


def test_observed_early_close_after_research_window(tmp_path):
 _,_,defs,status=fixtures(tmp_path)
 status[-1]['ts_event']='2024-03-04T18:00:00Z';status[-1]['ts_recv']='2024-03-04T18:00:00.01Z'
 paths=sources(tmp_path);paths['status']=pack(tmp_path,'status',status)
 result=q.assess(paths,mapping())
 assert result['days'][0]['candidate_readiness']=='STRUCTURAL_CANDIDATE'
 assert result['days'][0]['observed_early_close'] is True
 assert result['days'][0]['verified_close']=='2024-03-04T18:00:00+00:00'


def test_candidate_price_qa_reuses_adapter_without_labels(tmp_path,monkeypatch):
 for n in ('inventory','label'):
  monkeypatch.setattr(engine,n,lambda *a,**k:pytest.fail('No outcome access'))
 paths=sources(tmp_path);report=q.assess(paths,mapping())
 result=q.validate_candidate_prices(paths['ohlcv-1m'],report)
 assert result['price_qa_counts']=={'PASS':1}
 assert result['days'][0]['price_qa']['five_minute_bars']==33
 assert result['price_qa_exposure_dates']==['2024-03-04']
 assert result['research_execution_allowed'] is False


def test_excluded_days_do_not_reach_price_adapter(tmp_path,monkeypatch):
 from ict_cockpit.analysis import research_databento
 paths=sources(tmp_path,condition=True);report=q.assess(paths,mapping())
 monkeypatch.setattr(research_databento,'ingest',lambda *a,**k:pytest.fail('Excluded price access'))
 assert not q.validate_candidate_prices(paths['ohlcv-1m'],report)['price_qa_counts']


def test_window_scope_preserves_full_session_failure(tmp_path):
 _,_,_,status=fixtures(tmp_path)
 status[2:2]=[dict(status[0],ts_event='2024-03-04T03:00:00Z',ts_recv='2024-03-04T03:00:00Z',action='8',reason='3',is_trading='N'),dict(status[0],ts_event='2024-03-04T04:00:00Z',ts_recv='2024-03-04T04:00:00Z')]
 paths=sources(tmp_path);paths['status']=pack(tmp_path,'status',status)
 report=q.assess(paths,mapping())
 assert report['days'][0]['candidate_readiness']=='CALENDAR_UNRESOLVED'
 assert report['days'][0]['r001_scope_candidate'] is True
 assert not q.validate_candidate_prices(paths['ohlcv-1m'],report)['price_qa_counts']
 assert q.validate_candidate_prices(paths['ohlcv-1m'],report,scope='r001_window')['price_qa_counts']=={'PASS':1}


def test_window_scope_does_not_accept_in_window_halt(tmp_path):
 _,_,_,status=fixtures(tmp_path)
 status.insert(2,dict(status[0],ts_event='2024-03-04T14:00:00Z',ts_recv='2024-03-04T14:00:00Z',action='8',reason='3',is_trading='N'))
 paths=sources(tmp_path);paths['status']=pack(tmp_path,'status',status)
 report=q.assess(paths,mapping())
 assert not report['days'][0]['r001_scope_candidate']
 assert not q.validate_candidate_prices(paths['ohlcv-1m'],report,scope='r001_window')['price_qa_counts']


def test_exception_dossier_preserves_evidence_without_promoting(tmp_path):
 _,_,_,status=fixtures(tmp_path)
 status.insert(2,dict(status[0],ts_event='2024-03-04T14:00:00Z',ts_recv='2024-03-04T14:00:00Z',action='1',reason='3',is_trading='N'))
 paths=sources(tmp_path);paths['status']=pack(tmp_path,'status',status)
 report=q.assess(paths,mapping())
 before=json.dumps(report,sort_keys=True)
 evidence=q.exception_evidence(paths['status'],report)
 assert len(evidence['days'])==1
 assert evidence['days'][0]['nontrading_record_count']==1
 assert evidence['days'][0]['initial_state']['is_trading']=='Y'
 assert evidence['research_execution_allowed'] is False
 assert json.dumps(report,sort_keys=True)==before
 with pytest.raises(ValueError,match='changed'):
  q.exception_evidence(sources(tmp_path)['status'],report)


def test_condition_scope_distinguishes_prior_day_without_clearing():
 c={s:{'2024-03-03':'degraded','2024-03-04':'available'} for s in ('definition','status','ohlcv-1m')}
 x=q.condition_scope('2024-03-04',c)
 assert not x['required_window_flags'] and len(x['outside_window_date_flags'])==3
 assert x['eligibility_effect'].startswith('NONE')
 c['status'].pop('2024-03-04')
 assert q.condition_scope('2024-03-04',c)['required_window_flags']
 assert q.condition_scope('2024-03-04',{})['required_window_flags']


@pytest.mark.parametrize('day',['2024-03-08','2024-03-11','2024-11-01','2024-11-04'])
def test_condition_scope_dst_uses_correct_utc_date(day):
 assert q.condition_scope(day,{})['required_window_utc_dates']==[day]
