"""End-to-end tests for the offline report bundle and its failure modes."""
import json
import subprocess
import sys
from pathlib import Path
from shutil import copytree

import pytest
from jinja2 import TemplateError

from brahmaguard import reports
from brahmaguard.cli import main


@pytest.fixture
def args(tmp_path):
    base = copytree(Path(__file__).resolve().parents[1] / "examples", tmp_path / "examples")
    return ["compare", "--manifest", str(base / "manifest.json"),
            "--contract", str(base / "contract.json"), "--baseline", str(base / "baseline"),
            "--fixtures", str(base / "fixtures.jsonl"), "--out", str(tmp_path / "results"),
            "--candidate", str(base / "fail")]


@pytest.mark.parametrize("scenario,code", [("pass", 0), ("review", 1), ("fail", 2),
                                            ("incomplete", 3)])
def test_process(args, tmp_path, scenario, code):
    args[-1] = str(tmp_path / "examples" / scenario)
    proc = subprocess.run([sys.executable, "-m", "brahmaguard.cli", *args],
                          capture_output=True, text=True)
    assert proc.returncode == code
    out = tmp_path / "results"
    if code == 3:
        assert "INCOMPLETE" in proc.stderr and not out.exists()
        return
    payload = json.loads((out / "report.json").read_bytes())
    html = (out / "index.html").read_text(encoding="utf-8")
    assert payload["schema"] == 1 and payload["exit_code"] == code
    assert payload["verdict"] == scenario.upper()
    assert scenario.upper() in html and scenario.upper() in proc.stdout
    assert payload["generated_at"].endswith("+00:00")
    assert len(payload["hashes"]) == 7
    assert payload["candidate"]["configuration"] == scenario
    assert len(payload["by_source"]) == 1
    assert "@media print" in html and "break-inside:avoid" in html
    assert "fixture" in html and "billing" not in html + str(payload)
    if code == 2:
        assert payload["overall"]["candidate"]["compliant_pct"] == 75
        assert payload["overall"]["compliant_delta_pp"] == -25
        assert "75.00%" in html and "-25.00" in html
    for f in payload["findings"]:
        for k in ("source", "id", "key", "owner", "reason", "severity", "disposition"):
            assert f[k] in html


def test_usage(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["compare"])
    assert exc.value.code == 3
    assert "INCOMPLETE" in capsys.readouterr().err


def test_existing_destination(args, tmp_path, capsys):
    out = tmp_path / "results"
    out.mkdir()
    marker = out / "index.html"
    marker.write_bytes(b"original")
    assert main(args) == 3
    assert "destination exists" in capsys.readouterr().err
    assert marker.read_bytes() == b"original" and len(list(out.iterdir())) == 1


@pytest.mark.parametrize("error", [OSError, TemplateError])
def test_failed_render(args, tmp_path, monkeypatch, error):
    def fail(*unused):
        raise error("render failed")

    monkeypatch.setattr(reports.Environment, "get_template", fail)
    assert main(args) == 3
    assert not (tmp_path / "results").exists()
    assert not list(tmp_path.glob(".bg-*"))


def test_escaped_labels_and_private_values(args, tmp_path, capsys):
    contract = tmp_path / "examples/contract.json"
    obj = json.loads(contract.read_bytes())
    obj["sources"]["heartbeat"]["owner"] = "<script>bad()</script>"
    contract.write_text(json.dumps(obj))
    rows = tmp_path / "examples/fail/results.jsonl"
    rows.write_bytes(rows.read_bytes().replace(b'"5"', b'"private-marker"'))
    assert main(args) == 2
    out = tmp_path / "results"
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "private-marker" not in html + (out / "report.json").read_text() + capsys.readouterr().out


def test_resolved_and_parse_findings(args, tmp_path):
    rows = tmp_path / "examples/fail/results.jsonl"
    data = [json.loads(line) for line in rows.read_bytes().splitlines()]
    data[0].update(status="unparsed", fields={})
    rows.write_text("".join(json.dumps(row) + "\n" for row in data))
    args[6], args[-1] = args[-1], args[6]
    del args[7:9]
    assert main(args) == 0
    html = (tmp_path / "results/index.html").read_text(encoding="utf-8")
    assert "Improvements and additions" in html and "Parsing" in html
    assert "matched on declarations only" in html
