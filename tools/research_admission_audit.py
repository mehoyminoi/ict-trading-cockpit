"""Audit/compare immutable admission receipts. No prices, experiments or workspace DBs."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research as r,research_source_readiness as q


def read(path):
    def unique(pairs):
        value={}
        for key,item in pairs:
            if key in value:raise ValueError('Duplicate JSON key: '+key)
            value[key]=item
        return value
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique,
                      parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Nonfinite JSON: '+x)))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--baseline',type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output',type=Path)
    mode.add_argument('--verify',type=Path)
    a=p.parse_args(argv)
    try:
        if a.output and (a.output.exists() or a.output.is_symlink()):raise ValueError('Output exists; original preserved')
        manifest=read(a.manifest);baseline=read(a.baseline) if a.baseline else None
        result=q.admission_audit(manifest,baseline)
        if a.verify:q.verify_admission_audit(read(a.verify),manifest,baseline)
        else:r.atomic_new_json(a.output,result)
        print(json.dumps({'status':'VERIFIED' if a.verify else 'AUDIT_COMPLETE','total_dates':result['total_dates'],
                          'admitted_dates':result['admitted_dates'],'primary_counts':result['primary_counts'],
                          'audit_sha256':result['audit_sha256'],'outcomes':'NOT_RUN','execution_authorized':False}))
        return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print('Audit stopped: '+str(exc),file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
