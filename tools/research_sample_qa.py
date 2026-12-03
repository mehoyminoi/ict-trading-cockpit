"""Inspect the public FirstRate NQ sample as QA only; no event labels or trading inference.

Input is an already downloaded vendor ZIP. Raw data is not copied into the repository.
"""
import argparse,csv,io,json,sys,zipfile
from datetime import datetime,timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis import research, research_fvg


def inspect(path):
    raw=Path(path).read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        data=z.read('NQ_5min_sample.csv');readme=z.read('_readme_documentation.txt')
    stream=io.StringIO();w=csv.writer(stream,lineterminator='\n');w.writerow(['timestamp','open','high','low','close','volume'])
    dates=set();ny=ZoneInfo('America/New_York')
    reader=csv.reader(io.StringIO(data.decode('utf-8-sig')))
    if next(reader)!=['timestamp','open','high','low','close','volume']:
        raise ValueError('Unexpected sample header')
    for row in reader:
        if len(row)!=6:raise ValueError('Unexpected public-sample CSV structure')
        naive=datetime.strptime(row[0],'%Y-%m-%d %H:%M:%S')
        candidates=[]
        for fold in (0,1):
            t=naive.replace(tzinfo=ny,fold=fold);utc=t.astimezone(timezone.utc)
            if utc.astimezone(ny).replace(tzinfo=None)==naive and utc not in candidates:candidates.append(utc)
        if len(candidates)!=1:raise ValueError('Ambiguous/nonexistent sample local time; cannot guess DST')
        dates.add(str(naive.date()));w.writerow([candidates[0].isoformat(),*row[1:]])
    meta=dict(instrument='NQ',contract='UNSPECIFIED_PUBLIC_SAMPLE',adjustment='unknown',source='FirstRate public NQ sample',
        retrieved_at=datetime.now(timezone.utc).isoformat(),timestamp_semantics='bar_open',interval_seconds=300,
        price_unit='index_points',coverage_note='QA only; absent minutes not filled; contract identity unresolved')
    dataset=research.make_dataset(stream.getvalue().encode(),meta)
    try:research_fvg.validate_nq(dataset)
    except ValueError as e:rejection=str(e)
    else:raise AssertionError('Unspecified sample must not enter contract-specific FVG research')
    bars=research.verify_dataset(dataset)
    return {'source_url':'https://x01.frd-data.com/frd_sample_futures_NQ.zip',
       'zip_sha256':sha256(raw).hexdigest(),'csv_sha256':sha256(data).hexdigest(),'readme_sha256':sha256(readme).hexdigest(),
       'classification':'QA_DEVELOPMENT_EXPOSURE','exposed_dates':sorted(dates),
       'audit':dataset['audit'],'quarter_tick_violations':sum(any(v%Decimal('.25') for v in (b.open,b.high,b.low,b.close)) for b in bars),
       'raw_contract_readiness':'REJECTED','reason':rejection,
       'limitations':['No contract-level identity or adjustment verified; do not relabel as a raw contract.',
                      'No FVG counts, outcomes, edge estimates or execution results computed.',
                      'Raw vendor data excluded from repository/recovery redistribution.'],
       'license_source':'https://firstratedata.com/about/license'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--zip',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    research.atomic_new_json(a.output,inspect(a.zip));print('PASS: source QA completed; sample not eligible for frozen research')


if __name__=='__main__':main()
