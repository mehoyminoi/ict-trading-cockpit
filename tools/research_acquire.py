"""Plan offline; quote with local credentials; purchase only on explicit operator approval."""
import argparse,getpass,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research_acquisition as a

def main():
 p=argparse.ArgumentParser(description=__doc__);subs=p.add_subparsers(dest='command',required=True)
 for name in ('plan','quote','approve','submit','collect','reconcile','status'):
  s=subs.add_parser(name);s.add_argument('--workspace',type=Path,required=True)
  if name=='plan':
   s.add_argument('--start',required=True);s.add_argument('--end',required=True);s.add_argument('--purpose',required=True)
  if name in ('quote','submit','collect','reconcile'):s.add_argument('--allow-account-access',action='store_true')
  if name=='approve':
   s.add_argument('--quote',type=Path,required=True);s.add_argument('--max-estimated-usd',required=True);s.add_argument('--approved-by',required=True);s.add_argument('--acknowledge-estimate-risk',action='store_true')
  if name=='submit':s.add_argument('--execute-purchase',action='store_true')
  if name=='reconcile':s.add_argument('--schema',choices=a.SCHEMAS,required=True);s.add_argument('--job-id',required=True)
 args=p.parse_args()
 try:
  if args.command=='plan':
   obj=a.plan(args.start,args.end,args.purpose);a.initialize(args.workspace,obj)
  elif args.command=='status':
   with a.locked(args.workspace) as (_,_,obj):pass
  elif args.command=='approve':
   obj=a.approve(args.workspace,a.read_json(args.quote.read_bytes()),args.max_estimated_usd,args.approved_by,args.acknowledge_estimate_risk)
  else:
   a.require(args.allow_account_access,'Explicit --allow-account-access required; no account accessed')
   if args.command=='submit':a.require(args.execute_purchase,'Explicit --execute-purchase required; no purchase attempted')
   from ict_cockpit.analysis.research_databento_http import DatabentoHTTP
   key=os.environ.get('DATABENTO_API_KEY')
   if not key:
    a.require(sys.stdin.isatty(),'Set DATABENTO_API_KEY locally or use an interactive terminal; never paste it into chat')
    key=getpass.getpass('Databento API key (hidden, not saved): ')
   provider=DatabentoHTTP(key)
   if args.command=='quote':obj=a.record_quote(args.workspace,provider)
   elif args.command=='submit':obj=a.submit(args.workspace,provider)
   elif args.command=='collect':obj=a.acquire_files(args.workspace,provider)
   else:obj=a.reconcile(args.workspace,provider,args.schema,args.job_id)
  print(json.dumps(obj,sort_keys=True,indent=2));return 0
 except (ValueError,OSError,KeyError,TypeError) as exc:
  # Never render provider response bodies, signed URLs or secrets from unexpected exceptions.
  print('Acquisition stopped: '+(str(exc) if type(exc) is ValueError else type(exc).__name__+'; inspect local state and inputs'),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
