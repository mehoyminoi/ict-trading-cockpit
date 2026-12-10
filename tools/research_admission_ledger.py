"""Outcome-blind v1.2 ledger from existing QA receipts; no schedule inference or labels."""
import argparse,json,sys
from pathlib import Path
from datetime import date,datetime
from zoneinfo import ZoneInfo
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research_source_readiness as q,research as r


def build(readiness, exceptions, calendar=None, reference_state=None):
    m=readiness; rows=[]
    states={}
    if reference_state is not None:
        payload={k:v for k,v in reference_state.items() if k!='audit_sha256'}
        if r.digest(payload)!=reference_state['audit_sha256'] or reference_state['readiness_sha256']!=r.digest(m):
            raise ValueError('Reference state audit/report mismatch')
        if reference_state['source_receipts']!={k:m['source_receipts'][k] for k in ('definition','status')}:
            raise ValueError('Reference state archive mismatch')
        states={x['date']:x for x in reference_state['days']}
        if len(states)!=len(reference_state['days']):raise ValueError('Duplicate reference date')
    evidence_by_date={d['date']:d for d in exceptions['days']}
    refs={k:v['archive_sha256'] for k,v in m['source_receipts'].items()}
    if reference_state is not None:refs['reference_state_audit']=reference_state['audit_sha256']
    if calendar is not None:refs['calendar_registry']=r.digest(calendar)
    refs.update(readiness_report=r.digest(m),exception_report=r.digest(exceptions))
    for d in m['days']:
        scope=q.condition_scope(d['date'],d.get('vendor_conditions',{}))
        values=[v for a in scope['required_window_conditions'].values() for v in a.values()]
        vendor=next((s for s in ('missing','degraded','pending','unknown') if s in [v.lower() for v in values]),'available')
        if any(v.lower() not in ('available','missing','degraded','pending','unknown') for v in values):vendor='unknown'
        canonical=q.admission_contract(d['date'])
        expected_raw=canonical[:-2]+canonical[-1]
        defined=bool(d.get('instrument_id')) and d['symbol']==expected_raw
        price_pass=d.get('price_qa',{}).get('status')=='PASS'
        # No authoritative historical schedule table has yet been supplied. Existing
        # vendor status checks are evidence, not substitutes for exchange schedules.
        reviewed=q.calendar_evidence(calendar,d['date']) if calendar is not None else {'calendar':'unknown','evidence':None}
        gates=dict(calendar='weekend' if date.fromisoformat(d['date']).weekday()>=5 else reviewed['calendar'],
                   contract_defined=defined,bars_complete=price_pass,status='unknown',
                   interruption_overlap=False,vendor=vendor,inherited_verified=False,source_corrupt=False)
        state=states.get(d['date'])
        if state is not None:
            if state['identity']['symbol']!=d['symbol'] or state['identity']['instrument_id']!=d.get('instrument_id'):
                raise ValueError('Reference state identity mismatch')
            gates.update(contract_defined=defined and state['definition_verified'],status=state['status']['status'],
                         interruption_overlap=state['status']['interruption_overlap'],inherited_verified=state['inherited_verified'])
        detail=evidence_by_date.get(d['date'])
        if detail:
            detail=json.loads(json.dumps(detail))
            initial=detail.get('initial_state')
            records=([initial] if initial else [])+detail.get('window_records',[])
            ny=datetime.fromisoformat(d['date']).replace(tzinfo=ZoneInfo('America/New_York'))
            detail['interval_audit']=q.admission_status_intervals(records,
                ny.replace(hour=8,minute=45).isoformat(),ny.replace(hour=11,minute=30).isoformat(),
                instrument_id=d['instrument_id'],publisher_id='1')
        rows.append(dict(date=d['date'],contract=canonical,raw_symbol=d['symbol'],
             instrument_id=d.get('instrument_id'),partition=d['partition'],gates=gates,
             reference_state=state,evidence={'calendar':reviewed['evidence'],
             'status':refs.get('reference_state_audit') if state else None,
             'inheritance':refs.get('reference_state_audit') if state else None,'definition':refs['definition'] if defined else None,'price_qa':refs['readiness_report'] if price_pass else None},
             condition_scope=scope,bar_qa_state='PASS' if price_pass else 'NOT_VERIFIED',
             missing_minute_count=len(d.get('r001_missing_minute_starts',[])),
             previous_window_check=d.get('r001_status_window'),
             exception_evidence=detail,
             unresolved_dependencies=(['historical_exchange_schedule'] if reviewed['calendar']=='unknown' else [])+([] if gates['inherited_verified'] else ['verified_status_and_inheritance'])))
    return q.admission_manifest(rows,refs)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('readiness','exceptions','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--calendar',type=Path)
    p.add_argument('--reference-state',type=Path)
    p.add_argument('--definition',type=Path)
    p.add_argument('--status',type=Path)
    p.add_argument('--reference-state-output',type=Path)
    a=p.parse_args()
    if a.output.exists():raise SystemExit('Output exists; original preserved')
    readiness=json.loads(a.readiness.read_bytes())
    reference_state=json.loads(a.reference_state.read_bytes()) if a.reference_state else None
    if any((a.definition,a.status,a.reference_state_output)):
        if not all((a.definition,a.status,a.reference_state_output)) or a.reference_state:
            raise SystemExit('Supply both source archives and a new audit output, or an existing audit')
        if a.reference_state_output.exists():raise SystemExit('Audit output exists; original preserved')
        if a.reference_state_output.resolve()==a.output.resolve():raise SystemExit('Audit and ledger outputs must differ')
        reference_state=q.reference_state_audit({'definition':a.definition,'status':a.status},readiness)
        r.atomic_new_json(a.reference_state_output,reference_state)
    result=build(readiness,json.loads(a.exceptions.read_bytes()),json.loads(a.calendar.read_bytes()) if a.calendar else None,reference_state)
    r.atomic_new_json(a.output,result)
    print(json.dumps({k:result[k] for k in ('counts','total_dates','admitted_dates','manifest_sha256')}))
