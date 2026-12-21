"""Cross-version tests using captured Wazuh output."""
import json
from pathlib import Path
from shutil import copytree

import pytest

from brahmaguard.adapters import wazuh
from brahmaguard.cli import main
from brahmaguard.pairing import InputError
from brahmaguard.upgrade import run_matrix

BASE = Path(__file__).resolve().parents[1] / "examples"


def test_replay(tmp_path):
    out = tmp_path / "reports"
    assert main(["upgrade-wazuh", "--examples", str(BASE), "--out", str(out)]) == 1
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary["mode"] == "replay"
    assert summary["version_only_exit_code"] == 0
    assert len(summary["scenarios"]) == 5
    for row in summary["scenarios"]:
        folder = out / row["scenario"]
        report = json.loads((folder / "report.json").read_bytes())
        assert report["baseline"]["build"] == "4.13.1"
        assert report["candidate"]["build"] == "4.14.12"
        html = (folder / "index.html").read_text(encoding="utf8")
        assert "4.13.1" in html and "4.14.12" in html
        assert report["overall"]["candidate"]["parsed"] == 4
        assert report["verdict"] == row["verdict"]
        if row["configuration_changed"]:
            removed = row["scenario"] == "remove-region"
            assert row["verdict"] == ("REVIEW" if removed else "PASS")
            assert len(report["findings"]) == 4
            assert all(f["key"] == "region" for f in report["findings"])
        else:
            assert row["verdict"] == "PASS" and not report["findings"]
    with pytest.raises(InputError, match="exists"):
        run_matrix(BASE, out)


@pytest.mark.parametrize("key,value", [("build", "4.14.12"), ("configuration", "json"),
                                        ("product", "other"), ("mapping", "other")])
def test_mislabeled_evidence(tmp_path, key, value):
    base = copytree(BASE, tmp_path / "examples")
    path = base / "wazuh/4.13.1/extended/meta.json"
    path.write_text(json.dumps(json.loads(path.read_bytes()) | {key: value}))
    out = tmp_path / "reports"
    with pytest.raises(InputError):
        run_matrix(base, out)
    assert not out.exists() and not list(tmp_path.glob(".bg-*"))


def test_unapproved_build(tmp_path):
    with pytest.raises(InputError, match="unsupported"):
        wazuh.export("json", BASE / "fixtures.jsonl", tmp_path / "out", build="latest")


def test_live_failure_is_atomic(tmp_path, monkeypatch):
    def fail(*args):
        raise InputError("lab", "failed")
    monkeypatch.setattr(wazuh, "export", fail)
    dest = tmp_path / "reports"
    assert main(["upgrade-wazuh", "--live", "--out", str(dest)]) == 3
    assert not dest.exists()


def test_required_change_outweighs_review(tmp_path):
    base = copytree(BASE, tmp_path / "examples")
    path = base / "wazuh/json/results.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    del rows[0]["fields"]["ready"]
    path.write_text("".join(json.dumps(row)+"\n" for row in rows))
    summary = run_matrix(base, tmp_path / "out")
    assert summary["exit_code"] == summary["version_only_exit_code"] == 2
