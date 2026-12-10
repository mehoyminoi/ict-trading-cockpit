"""Numerical oracles, contamination boundaries, artifact recovery and actual CLI."""
import copy
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys

import pytest

from ict_cockpit.analysis.research import (
    atomic_new_json, closed_bars_as_of, evaluate, instant, make_dataset,
    make_result, parse_bars, verify_dataset, verify_result,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/research"
RAW = (FIXTURE / "bars.csv").read_bytes()
META = json.loads((FIXTURE / "metadata.json").read_text())
DEFINITION = json.loads((FIXTURE / "experiment.json").read_text())


def test_hand_calculated_oracle_and_partition_end():
    result = evaluate(make_dataset(RAW, META), DEFINITION)
    assert [r["forward_change"] for r in result["rows"]] == ["2", "-4", "1", "4", None]
    assert result["summary"] == dict(origins=5, observed_retrospectively=4, excluded_gap=0,
        censored_partition_end=1, mean_forward_change="0.75", positive=3, zero=0, negative=1)
    assert result["rows"][0]["origin_time"] == "2026-09-01T14:00:00+00:00"
    assert result["rows"][0]["outcome_time"] == "2026-09-01T14:05:00+00:00"


def test_multibar_oracle_and_empty_selection():
    dataset = make_dataset(RAW, META)
    result = evaluate(dataset, dict(DEFINITION, horizon_bars=2))
    assert [r["forward_change"] for r in result["rows"]] == ["-2", "-3", "5", None, None]
    assert result["summary"]["mean_forward_change"] == "0"
    result = evaluate(dataset, dict(DEFINITION, sample_start="2027-01-01T00:00:00Z", sample_end="2027-01-02T00:00:00Z"))
    assert result["summary"]["mean_forward_change"] is None
    assert result["summary"]["origins"] == 0


def test_partition_does_not_borrow_outcomes_from_holdout():
    definition = dict(DEFINITION, sample_end="2026-09-01T10:10:00-04:00")
    result = evaluate(make_dataset(RAW, META), definition)
    assert [r["forward_change"] for r in result["rows"]] == ["2", None]
    assert result["rows"][-1]["outcome_time"] is None


def test_closed_prefix_unchanged_by_future_price_mutation():
    bars = parse_bars(RAW.decode(), META)
    future = RAW.replace(b"103,104,98,99,30", b"103,999,1,999,30")
    changed = parse_bars(future.decode(), META)
    before = "2026-09-01T10:05:00-04:00"
    assert closed_bars_as_of(bars, before) == closed_bars_as_of(changed, before)
    assert len(closed_bars_as_of(bars, "2026-09-01T10:04:59-04:00")) == 1
    assert len(closed_bars_as_of(bars, before)) == 2


def test_gap_is_explicit_never_bridged_or_filled():
    lines = RAW.splitlines(keepends=True)
    dataset = make_dataset(b"".join(lines[:3] + lines[4:]), META)
    result = evaluate(dataset, DEFINITION)
    assert len(dataset["audit"]["gaps"]) == 1
    assert dataset["audit"]["gaps"][0]["seconds"] == 300
    assert [r["status"] for r in result["rows"]] == ["observed_retrospectively", "excluded_gap", "observed_retrospectively", "censored_partition_end"]


@pytest.mark.parametrize("bad", [
    RAW.replace(b"09:55:00-04:00", b"09:55:00"),
    RAW.replace(b"100,102,99,101,10", b"100,99,99,101,10"),
    RAW.replace(b"100,102,99,101,10", b"100,102,99,101,-10"),
    RAW.replace(b"100,102,99,101,10", b"100,NaN,99,101,10"),
    RAW.replace(b"100,102,99,101,10", b"100,Infinity,99,101,10"),
    RAW.replace(b"100,102,99,101,10", b"100,102,99,101,"),
    RAW.replace(b"100,102,99,101,10", b"100,102,99,101,10,extra"),
    RAW.replace(b"10:00:00", b"09:55:00"),
    RAW.replace(b"10:00:00", b"09:59:00"),
    b"\n".join([RAW.splitlines()[0], RAW.splitlines()[2], RAW.splitlines()[1]]),
    b"timestamp,open,high,low,close,volume\n",
    RAW.replace(b"timestamp", b"time"),
])
def test_rejects_bad_data(bad):
    with pytest.raises(ValueError):
        make_dataset(bad, META)


@pytest.mark.parametrize("key,value", [("interval_seconds", 0), ("interval_seconds", True),
    ("interval_seconds", 2.5), ("timestamp_semantics", "guess"), ("source", ""),
    ("retrieved_at", "2026-09-01")])
def test_metadata_requires_explicit_valid_semantics(key, value):
    with pytest.raises(ValueError):
        make_dataset(RAW, dict(META, **{key: value}))


def test_negative_prices_are_legal_and_open_close_labels_differ():
    raw = b"timestamp,open,high,low,close,volume\n2026-09-01T10:00:00Z,-5,-1,-6,-2,0\n"
    opened = parse_bars(raw.decode(), META)[0]
    closed = parse_bars(raw.decode(), dict(META, timestamp_semantics="bar_close"))[0]
    assert opened.start == closed.end
    assert opened.end - closed.end == timedelta(minutes=5)


def test_dst_offsets_and_futures_day_boundary():
    assert instant("2026-11-01T01:30:00-05:00") - instant("2026-11-01T01:30:00-04:00") == timedelta(hours=1)
    raw = b"timestamp,open,high,low,close,volume\n2026-11-01T17:55:00-05:00,1,1,1,1,0\n"
    result = evaluate(make_dataset(raw, META), dict(DEFINITION,
        sample_start="2026-11-01T17:00:00-05:00", sample_end="2026-11-01T19:00:00-05:00"))
    assert result["rows"][0]["futures_trading_day"] == "2026-11-02"
    assert result["rows"][0]["new_york_time"].endswith("-05:00")


@pytest.mark.parametrize("key,value", [("horizon_bars", 0), ("horizon_bars", True),
    ("partition", "proven"), ("engine", "silver-bullet"), ("availability_basis", "verified"),
    ("sample_end", DEFINITION["sample_start"]), ("question", "")])
def test_invalid_definitions_rejected(key, value):
    with pytest.raises(ValueError):
        evaluate(make_dataset(RAW, META), dict(DEFINITION, **{key: value}))


def test_exact_source_and_tampering():
    dataset = make_dataset(b"\xef\xbb\xbf" + RAW.replace(b"\n", b"\r\n"), META)
    assert bytes.fromhex(dataset["source_hex"]).startswith(b"\xef\xbb\xbf")
    verify_dataset(dataset)
    for key in ("metadata", "audit", "source_sha256", "bars_sha256", "dataset_id"):
        changed = copy.deepcopy(dataset)
        changed[key] = {} if isinstance(changed[key], dict) else "changed"
        with pytest.raises(ValueError):
            verify_dataset(changed)


def test_result_reproducibility_and_tampering():
    dataset = make_dataset(RAW, META)
    result = make_result(dataset, DEFINITION)
    verify_result(dataset, result)
    changed = copy.deepcopy(result)
    changed["result"]["rows"][0]["forward_change"] = "999"
    with pytest.raises(ValueError):
        verify_result(dataset, changed)
    with pytest.raises(ValueError):
        verify_result(make_dataset(RAW.replace(b"101,104,100,103", b"101,104,100,102"), META), result)


def test_exclusive_publication_preserves_existing_file_and_symlink(tmp_path):
    path = tmp_path / "result.json"
    atomic_new_json(path, {"a": 1})
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        atomic_new_json(path, {"a": 2})
    link = tmp_path / "link.json"
    link.symlink_to(path)
    with pytest.raises(FileExistsError):
        atomic_new_json(link, {"a": 2})
    assert path.read_bytes() == before
    assert not list(tmp_path.glob(".ict-research-*"))


def test_real_cli_ingest_run_verify_and_no_overwrite(tmp_path):
    dataset, result = tmp_path / "data.json", tmp_path / "result.json"
    def command(*args):
        return subprocess.run([sys.executable, str(ROOT / "tools/research.py"), *map(str, args)],
                              text=True, capture_output=True, cwd=tmp_path)
    ingest = ("ingest", "--csv", FIXTURE / "bars.csv", "--metadata", FIXTURE / "metadata.json", "--output", dataset)
    assert command(*ingest).returncode == 0
    assert command(*ingest).returncode == 2
    run = command("run", "--dataset", dataset, "--definition", FIXTURE / "experiment.json", "--output", result)
    assert run.returncode == 0, run.stderr
    verify = command("verify", "--dataset", dataset, "--result", result)
    assert verify.returncode == 0, verify.stderr
    assert "reproduced result" in verify.stdout
    assert not list(tmp_path.glob("*.db"))


def test_decimal_precision_is_exact_and_unaffected_by_caller_context():
    from decimal import localcontext
    raw = b"timestamp,open,high,low,close,volume\n2026-09-01T09:55:00-04:00,0.1,0.1,0.1,0.1,0\n2026-09-01T10:00:00-04:00,0.3,0.3,0.3,0.3,0\n"
    with localcontext() as context:
        context.prec = 2
        result = evaluate(make_dataset(raw, META), DEFINITION)
    assert result["rows"][0]["forward_change"] == "0.2"


@pytest.mark.parametrize("value", [b"1e16", b"1e-13"])
def test_numeric_envelope_prevents_silent_rounding(value):
    raw = b"timestamp,open,high,low,close,volume\n2026-09-01T09:55:00-04:00," + b",".join([value] * 4) + b",0\n"
    with pytest.raises(ValueError, match="supported magnitude"):
        make_dataset(raw, META)


def test_actual_recording_time_is_integrity_protected():
    dataset = make_dataset(RAW, META)
    result = make_result(dataset, DEFINITION)
    result["recorded_at"] = "2000-01-01T00:00:00Z"
    with pytest.raises(ValueError, match="integrity"):
        verify_result(dataset, result)


def test_changed_definition_and_engine_are_not_silent_reinterpretations():
    from ict_cockpit.analysis.research import digest
    dataset = make_dataset(RAW, META)
    assert evaluate(dataset, DEFINITION)["definition_id"] != evaluate(dataset, dict(DEFINITION, revision="v2"))["definition_id"]
    artifact = make_result(dataset, DEFINITION)
    artifact["engine_sources"]["research.py"] = "different"
    artifact["artifact_id"] = digest({k: v for k, v in artifact.items() if k != "artifact_id"})
    with pytest.raises(ValueError, match="Engine source differs"):
        verify_result(dataset, artifact)


def test_duplicate_metadata_keys_fail_in_cli_without_output(tmp_path):
    metadata = tmp_path / 'metadata.json'
    metadata.write_text('{"source":"first","source":"second"}')
    output = tmp_path / 'out.json'
    run = subprocess.run([sys.executable, str(ROOT / 'tools/research.py'), 'ingest',
        '--csv', str(FIXTURE / 'bars.csv'), '--metadata', str(metadata), '--output', str(output)],
        text=True, capture_output=True)
    assert run.returncode == 2
    assert 'Duplicate JSON key' in run.stderr
    assert not output.exists()


def test_gap_anywhere_in_multibar_horizon_excludes_label():
    lines = RAW.splitlines(keepends=True)
    dataset = make_dataset(b''.join(lines[:3] + lines[4:]), META)
    result = evaluate(dataset, dict(DEFINITION, horizon_bars=2))
    assert [r['status'] for r in result['rows']] == ['excluded_gap', 'excluded_gap', 'censored_partition_end', 'censored_partition_end']


@pytest.mark.parametrize("fraction,expected", [("1",100000),("01",10000),("001",1000),("0001",100),("00001",10),("000001",1)])
@pytest.mark.parametrize("offset", ["Z", "+00:00", "-05:00"])
def test_short_fractional_seconds_keep_exact_value(fraction, expected, offset):
    value = instant("2024-03-03T23:00:00." + fraction + offset)
    assert value.microsecond == expected
    assert value.utcoffset() == timedelta(0)
    assert value.hour == (4 if offset == "-05:00" else 23)


@pytest.mark.parametrize("value", ["2024-03-03T23:00:00.01", "2024-03-03T23:00:00..01Z", "2024-03-03T23:00:00.01+25:00"])
def test_fraction_normalization_keeps_invalid_inputs_rejected(value):
    with pytest.raises(ValueError, match="Invalid offset-aware timestamp"):
        instant(value)
