"""Generate structural candidate readiness only; no research outcomes."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research_source_readiness as q,research as r
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('definition','status','ohlcv-1m','map','output'):p.add_argument('--'+name,type=Path,required=True)
 p.add_argument("--validate-prices",action="store_true")
 p.add_argument("--price-scope",choices=("full_session","r001_window"),default="full_session")
 a=p.parse_args()
 if a.output.exists():raise SystemExit('Output already exists; original preserved')
 report=q.assess({'definition':a.definition,'status':a.status,'ohlcv-1m':a.ohlcv_1m},a.map.read_bytes())
 if a.validate_prices:report=q.validate_candidate_prices(a.ohlcv_1m,report,scope=a.price_scope)
 r.atomic_new_json(a.output,report)
 print(json.dumps({'research_execution_allowed':False,'outcomes':'NOT_RUN','candidate_readiness_counts':report['summary']['candidate_readiness_counts']}))
