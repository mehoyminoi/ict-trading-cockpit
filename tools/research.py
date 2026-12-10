"""Offline data ingestion and descriptive experiments; never opens Cockpit DBs."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ict_cockpit.analysis.research import atomic_new_json, make_dataset, make_result, verify_dataset, verify_result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="Validate a canonical OHLCV CSV and retain its exact source bytes")
    ingest.add_argument("--csv", type=Path, required=True)
    ingest.add_argument("--metadata", type=Path, required=True)
    ingest.add_argument("--output", type=Path, required=True)
    run = commands.add_parser("run", help="Run a versioned descriptive forward-close experiment")
    run.add_argument("--dataset", type=Path, required=True)
    run.add_argument("--definition", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    verify = commands.add_parser("verify", help="Check dataset integrity and optionally reproduce a result")
    verify.add_argument("--dataset", type=Path, required=True)
    verify.add_argument("--result", type=Path)
    provider = commands.add_parser("ingest-databento", help="Offline pretty OHLCV-1m CSV to audited five-minute dataset")
    provider.add_argument("--csv", type=Path, required=True)
    provider.add_argument("--manifest", type=Path, required=True)
    provider.add_argument("--output", type=Path, required=True)
    for name in ("fvg", "verify-fvg"):
        sub = commands.add_parser(name, help="Exploratory completed FVG/control inventory, no inference or fills")
        sub.add_argument("--dataset", type=Path, required=True)
        if name == "fvg":
            sub.add_argument("--definition", type=Path, required=True)
            sub.add_argument("--output", type=Path, required=True)
        else:
            sub.add_argument("--result", type=Path, required=True)
    for name in ("r001", "r001-qa", "r001-r4", "verify-r001", "report-r001"):
        sub = commands.add_parser(name, help="Frozen R001; source QA is separate from quarantined labels")
        sub.add_argument("--dataset", type=Path, action="append", required=True)
        if name not in ("verify-r001", "report-r001"):
            sub.add_argument("--manifest", type=Path, required=True)
            sub.add_argument("--output", type=Path, required=True)
        else:
            sub.add_argument("--result", type=Path, required=True)
    args = parser.parse_args(argv)
    def read(path):
        def unique_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f"Duplicate JSON key: {key}")
                result[key] = value
            return result
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    try:
        if args.command in ("r001", "r001-qa", "r001-r4", "verify-r001", "report-r001"):
            from ict_cockpit.analysis import research_r001
            inputs = [read(p) for p in args.dataset]
            if args.command in ("verify-r001", "report-r001"):
                artifact=read(args.result)
                research_r001.verify_result(inputs, artifact)
                print(research_r001.report_text(artifact) if args.command=="report-r001" else "PASS: reproduced frozen R001 artifact")
            else:
                manifest = read(args.manifest)
                if args.command == "r001-r4":
                    artifact = research_r001.make_result(inputs, manifest, analysis="R4")
                else:
                    artifact = research_r001.qa(inputs, manifest) if args.command == "r001-qa" else research_r001.make_result(inputs, manifest)
                atomic_new_json(args.output, artifact)
                print(json.dumps({"status":"PASS", "output":str(args.output), "mode":args.command}))
        elif args.command == "ingest-databento":
            from ict_cockpit.analysis.research_databento import ingest
            artifact = ingest(args.csv.read_bytes(), read(args.manifest))
            atomic_new_json(args.output, artifact)
            print(json.dumps({"status":"PASS", "ingestion_id":artifact["ingestion_id"],
                              "omitted_partial_buckets":artifact["omitted_partial_buckets"]}))
        elif args.command in ("fvg", "verify-fvg"):
            from ict_cockpit.analysis import research_fvg, research_databento
            dataset = read(args.dataset)
            if dataset.get("format") == research_databento.REVISION:
                dataset = research_databento.verify(dataset)
            if args.command == "fvg":
                artifact = research_fvg.make_result(dataset, read(args.definition))
                atomic_new_json(args.output, artifact)
                print(json.dumps({"status":"PASS", "calculation_id":artifact["calculation_id"],
                                  "summary":artifact["result"]["summary"]}))
            else:
                research_fvg.verify_result(dataset, read(args.result))
                print("PASS: FVG dataset and reproduced result")
        elif args.command == "ingest":
            bundle = make_dataset(args.csv.read_bytes(), read(args.metadata))
            atomic_new_json(args.output, bundle)
            print(json.dumps({"status": "PASS", "dataset_id": bundle["dataset_id"], "audit": bundle["audit"]}, indent=2))
        elif args.command == "run":
            artifact = make_result(read(args.dataset), read(args.definition))
            atomic_new_json(args.output, artifact)
            print(json.dumps({"status": "PASS", "artifact_id": artifact["artifact_id"],
                              "summary": artifact["result"]["summary"], "limits": artifact["result"]["limits"]}, indent=2))
        else:
            dataset = read(args.dataset)
            verify_dataset(dataset)
            if args.result:
                verify_result(dataset, read(args.result))
            print("PASS: dataset integrity" + (" and reproduced result" if args.result else ""))
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as exc:
        print(f"Research command failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
