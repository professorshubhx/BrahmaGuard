import json
from pathlib import Path
from shutil import copytree

import pytest

from brahmaguard.adapters import canonical
from brahmaguard.pairing import InputError, load_inputs


@pytest.fixture
def root(tmp_path):
    return copytree(Path(__file__).resolve().parents[1] / "examples", tmp_path / "run")


def run(root, name="pass"):
    return load_inputs(root / "manifest.json", root / "contract.json",
                       root / "baseline", root / name, fixtures=root / "fixtures.jsonl")


def test_order_and_hashes(root):
    data = run(root)
    assert len(data.hashes) == 7
    assert data.hashes["fixtures.jsonl"] == data.manifest.dataset_sha256
    assert len(data.pairs) == 4
    for i, pair in enumerate(data.pairs, 1):
        assert pair.baseline == pair.candidate
        assert (pair.baseline_line, pair.candidate_line) == (i, 5-i)


def test_changes_are_evidence(root):
    assert run(root, "fail").pairs[1].candidate.fields["duration_ms"] == "5"
    assert "region" not in run(root, "review").pairs[1].candidate.fields
    with pytest.raises(InputError, match="missing 1 result") as err:
        run(root, "incomplete")
    assert (err.value.verdict, err.value.exit_code) == ("INCOMPLETE", 3)


@pytest.mark.parametrize("file,key,value", [
    ("baseline/meta.json", "dataset_sha256", "0"*64),
    ("pass/meta.json", "dataset_sha256", "0"*64),
    ("pass/meta.json", "product", "other"),
    ("pass/meta.json", "mapping", "other"),
    ("manifest.json", "schema", 2),
    ("manifest.json", "fixtures", []),
    ("contract.json", "sources", {"other": {"owner": "a", "required": {"a": "number"}}}),
])
def test_incompatible(root, file, key, value):
    path = root / file
    obj = json.loads(path.read_bytes())
    obj[key] = value
    path.write_bytes(json.dumps(obj).encode())
    with pytest.raises(InputError):
        run(root)


@pytest.mark.parametrize("raw,reason", [
    (b"\xff", "UTF-8"),
    (b"", "malformed"),
    (b'{"id":', "malformed"),
    (b'{"fields":{"a":1,"a":2}}', "duplicate JSON"),
    (b'{"id":"hb-03","status":"parsed","fields":{}}', "duplicate fixture"),
    (b'{"id":"PRIVATE","status":"parsed","fields":{}}', "unexpected fixture"),
    (b'{"id":"hb-02","status":"unavailable","fields":{}}', "unavailable"),
    (b'{"id":"hb-02","status":"PRIVATE","fields":{}}', "invalid status"),
    (b'{"id":"hb-02","status":"parsed","fields":{"PRIVATE":1}}', "undeclared"),
    (b'{"id":"hb-02","status":"parsed","fields":{"duration_ms":NaN}}', "invalid"),
    (b'{"id":"hb-02","status":"parsed","fields":{"duration_ms":1e999}}', "invalid"),
    (b'{"PRIVATE":"PRIVATE"}', "invalid"),
    # CPython can hit the recursion limit or the missing closing bracket first.
    (b"["*2000, "malformed JSON|excessively nested JSON"),
])
def test_bad_row(root, raw, reason):
    path = root / "pass/results.jsonl"
    lines = path.read_bytes().splitlines()
    lines[1] = raw
    path.write_bytes(b"\r\n".join(lines))
    with pytest.raises(InputError, match=reason) as err:
        run(root)
    assert err.value.line == 2
    assert err.value.file == "candidate/results.jsonl"
    assert "PRIVATE" not in str(err.value)


@pytest.mark.parametrize("row", [
    {"status": "unparsed", "fields": {}},
    {"status": "parsed", "fields": {"duration_ms": None}},
])
def test_preserve_parse_failures_and_missing_values(root, row):
    path = root / "baseline/results.jsonl"
    lines = path.read_bytes().splitlines()
    lines[0] = json.dumps({"id": "hb-00", **row}).encode()
    path.write_bytes(b"\n".join(lines))
    assert run(root).pairs[0].baseline.fields == row["fields"]


def test_fixture_digest(root):
    (root / "fixtures.jsonl").write_bytes(b"changed")
    with pytest.raises(InputError, match="fixture digest"):
        run(root)


def test_missing_file(root):
    with pytest.raises(InputError, match="cannot read"):
        run(root, "absent")


def test_limits(root, monkeypatch):
    monkeypatch.setattr(canonical, "MAX_ROWS", 3)
    with pytest.raises(InputError, match="too many rows"):
        run(root)
    monkeypatch.setattr(canonical, "MAX_BYTES", 10)
    with pytest.raises(InputError, match="size limit"):
        run(root)


def test_recursion_error_has_safe_diagnostic(monkeypatch):
    def exceed_limit(*args, **kwargs):
        raise RecursionError("private input")

    monkeypatch.setattr(canonical.json, "loads", exceed_limit)
    with pytest.raises(InputError, match="excessively nested JSON") as exc:
        canonical.parse(b"[]", canonical.Result, "results.jsonl", 2)
    assert exc.value.line == 2
    assert "private input" not in str(exc.value)
