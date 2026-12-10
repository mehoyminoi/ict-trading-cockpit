"""Package the existing offline research owners; no alternate engine or GUI dependency."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def build(destination):
    owners=['research','research_fvg','research_databento','research_r001','research_statistics','research_r4','research_pilot','research_metadata','research_acquisition','research_databento_http','research_source_readiness','market_time']
    paths=[Path('src/ict_cockpit/analysis')/(name+'.py') for name in owners]
    paths += [Path('src/ict_cockpit/__init__.py'),Path('src/ict_cockpit/analysis/__init__.py'),
              Path('tools/research.py'),Path('tools/research_pilot_qa.py'),Path('tools/research_metadata_qa.py'),Path('tools/research_acquire.py'),Path('tools/research_source_readiness.py'),Path('tools/research_admission_ledger.py'),Path('tools/research_admission_audit.py'),Path('docs/RESEARCH_LOCAL_PILOT_QA_V1.md'),Path('docs/RESEARCH_METADATA_QA_V1.md'),Path('docs/RESEARCH_ACQUISITION_WORKFLOW_V1.md')]
    paths += [p.relative_to(ROOT) for p in (ROOT/'src/ict_cockpit/research_protocols').rglob('*')
              if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
    payload={p.as_posix():(ROOT/p).read_bytes() for p in paths}
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    dirty=bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip())
    payload['ENGINE_REVISION.json']=json.dumps({'commit':commit,'dirty':dirty,'scope':'existing engine, offline pilot QA; no UI or database'},sort_keys=True).encode()
    payload['SHA256SUMS']=''.join(sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(payload.items())).encode()
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,body in sorted(payload.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,3,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,body)
    return sha256(Path(destination).read_bytes()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    print(build(p.parse_args().output))
