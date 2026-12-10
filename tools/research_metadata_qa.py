"""Offline reference validation; new output directory only, no labels or network."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research_metadata as m
from ict_cockpit.analysis.research import atomic_new_json

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('definition','status','ingestion','manifest','output'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args()
 try:
  if a.output.exists():raise ValueError('Output directory already exists')
  updated,receipt=m.assess(a.definition,a.status,m.read_json(a.ingestion.read_bytes()),m.read_json(a.manifest.read_bytes()))
  a.output.mkdir(mode=0o700)
  atomic_new_json(a.output/'manifest.json',updated);atomic_new_json(a.output/'reference-QA.json',receipt)
  print(json.dumps({'status':'PASS','receipt_id':receipt['receipt_id'],'label_access':'NOT_RUN','exclusions':receipt['engine_qa']['exclusions']}))
 except (ValueError,OSError,KeyError,TypeError) as exc:
  print('Reference QA failed: '+str(exc),file=sys.stderr);return 2
 return 0
if __name__=='__main__':raise SystemExit(main())
