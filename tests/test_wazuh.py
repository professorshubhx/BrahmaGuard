"""Replay captured outputs by default. Opt in to fresh, isolated Docker runs."""
import json
import os
import subprocess
from pathlib import Path

import pytest

from brahmaguard.adapters import wazuh
from brahmaguard.cli import main
from brahmaguard.compare import compare
from brahmaguard.pairing import InputError, load_inputs

BASE = Path(__file__).resolve().parents[1] / "examples"
LAB = BASE / "wazuh"


@pytest.mark.parametrize("before,after,verdict,disposition", [
    ("basic", "extended", "PASS", "added"),
    ("extended", "basic", "REVIEW", "new"),
])
def test_lab_comparison(before, after, verdict, disposition):
    inputs = load_inputs(BASE / "heartbeat-manifest.json", BASE / "wazuh-contract.json",
                         LAB / before, LAB / after, fixtures=BASE / "heartbeat.txt")
    result = compare(inputs)
    assert result.verdict == verdict
    assert len(result.findings) == 4
    assert all(f.key == "region" and f.disposition == disposition for f in result.findings)


def test_real_json_observed_types():
    inputs = load_inputs(BASE / "manifest.json", BASE / "contract.json", LAB / "json",
                         LAB / "json", fixtures=BASE / "fixtures.jsonl")
    assert inputs.pairs[0].candidate.fields["ready"] == "false"
    assert inputs.pairs[0].candidate.fields["duration_ms"] == "0"
    result = compare(inputs)
    assert result.verdict == "REVIEW" and result.overall.issues == 8
    assert all(f.disposition == "persistent" for f in result.findings)


def test_mapping_and_isolation(monkeypatch, tmp_path):
    def fake(cmd, **kw):
        assert "--network=none" in cmd and "--rm" in cmd and "--pull=never" in cmd
        assert not {"--privileged", "-v", "--mount", "-p"}.intersection(cmd)
        assert kw["input"] == (BASE / "fixtures.jsonl").read_bytes()
        rows = [["json", {"id": f"hb-0{i}", "ready": False, "duration_ms": 0,
                          "service": {"name": "demo"}, "private": "hidden"}] for i in range(4)]
        return subprocess.CompletedProcess(cmd, 0, stdout=b"\n".join(json.dumps(r).encode() for r in rows))

    monkeypatch.setattr(wazuh.subprocess, "run", fake)
    dest = tmp_path / "snapshot"
    wazuh.export("json", BASE / "fixtures.jsonl", dest)
    fields = json.loads((dest / "results.jsonl").read_bytes().splitlines()[0])["fields"]
    assert fields["ready"] is False and type(fields["duration_ms"]) is int
    assert fields["service.name"] == "demo" and "private" not in fields
    with pytest.raises(InputError, match="exists"):
        wazuh.export("json", BASE / "fixtures.jsonl", dest)


@pytest.mark.parametrize("raw", [b"", b"invalid\n"*4, b'["json",{"id":"hb-00"}]\n'*4,
                                 b'["other",{}]\n'*4])
def test_bad_capture(raw):
    with pytest.raises(InputError):
        wazuh.normalize(raw, "json")


def test_wrong_fixture_before_launch(monkeypatch, tmp_path):
    monkeypatch.setattr(wazuh, "capture", lambda *args: pytest.fail("unexpected launch"))
    with pytest.raises(InputError, match="bundled"):
        wazuh.export("basic", BASE / "fixtures.jsonl", tmp_path / "out")


def test_container_failure(monkeypatch, tmp_path, capsys):
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("private-marker", 90)

    monkeypatch.setattr(wazuh.subprocess, "run", fail)
    out = tmp_path / "out"
    assert main(["export-wazuh", "--profile", "basic", "--fixtures",
                 str(BASE / "heartbeat.txt"), "--out", str(out)]) == 3
    assert "private-marker" not in capsys.readouterr().err and not out.exists()


@pytest.mark.skipif(os.getenv("BG_LIVE") != "1", reason="set BG_LIVE=1 for isolated Wazuh")
@pytest.mark.parametrize("profile", ["basic", "extended", "json"])
@pytest.mark.parametrize("build", wazuh.IMAGES)
def test_live_export(tmp_path, profile, build):
    path = BASE / ("fixtures.jsonl" if profile == "json" else "heartbeat.txt")
    dest = tmp_path / profile
    wazuh.export(profile, path, dest, os.getenv("BG_WSL"), build)
    reference = LAB if build == wazuh.DEFAULT else LAB / build
    for name in ("meta.json", "results.jsonl"):
        assert (dest / name).read_bytes() == (reference / profile / name).read_bytes()
