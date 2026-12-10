#!/usr/bin/env python3
"""Offline, no-price report for the acquired Dispatch 008 pilot. No credentials."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ict_cockpit.analysis.research_pilot import assess,write_outputs


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True,help='New directory; existing paths are refused')
    args=parser.parse_args()
    if args.output.exists():parser.error('Output already exists; choose a new directory')
    try:
        receipt,report=assess(args.archive)
        write_outputs(args.output,receipt,report)
    except Exception as exc:
        # Underlying parser errors may embed a raw row: do not display them in shareable terminal output.
        print('QA FAILED: '+type(exc).__name__+'. No market values printed. Preserve the original archive; report this status for diagnosis.',file=sys.stderr)
        return 1
    print(report['status'])
    print('Share only: '+str(args.output/'SHAREABLE-QA-report.json'))
    print('Keep PRIVATE-ingestion-do-not-upload.json and original ZIP local. No experiments executed.')
    return 0

if __name__=='__main__':raise SystemExit(main())
