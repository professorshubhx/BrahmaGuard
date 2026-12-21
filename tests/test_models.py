from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

from brahmaguard.models import Contract, Manifest, Metadata, Result, Source

BASE = Path(__file__).resolve().parents[1] / "examples"


def load(name):
    return [Result.model_validate_json(line) for line in
            (BASE / name / "results.jsonl").read_bytes().splitlines()]


@pytest.mark.parametrize("name", ["baseline", "pass", "review", "fail", "incomplete"])
def test_sample_contract(name):
    manifest = Manifest.model_validate_json((BASE / "manifest.json").read_bytes())
    contract = Contract.model_validate_json((BASE / "contract.json").read_bytes())
    meta = Metadata.model_validate_json((BASE / name / "meta.json").read_bytes())
    assert meta.dataset_sha256 == manifest.dataset_sha256 == sha256(
        (BASE / "fixtures.jsonl").read_bytes()).hexdigest()
    assert meta.capture == "synthetic"
    sources = {f.id: contract.sources[f.source] for f in manifest.fixtures}
    rows = load(name)
    ids = {r.id for r in rows}
    assert len(ids) == len(rows)
    assert sources.keys() - ids == ({"hb-03"} if name == "incomplete" else set())
    for row in rows:
        source = sources[row.id]
        assert source.required.keys() <= row.fields.keys() <= (
            source.required.keys() | source.optional.keys())


def test_scenario_deltas():
    expected = load("baseline")
    assert load("pass") == expected[::-1]
    assert expected[0].fields["ready"] is False
    assert type(expected[0].fields["duration_ms"]) is int
    expected[1].fields["duration_ms"] = "5"
    assert load("fail") == expected
    expected[1].fields["duration_ms"] = 5
    del expected[1].fields["region"]
    assert load("review") == expected


@pytest.mark.parametrize("patch", [
    {"schema": True}, {"schema": "1"}, {"schema": 2}, {"extra": "value"},
    {"dataset_sha256": "bad"}, {"fixtures": []},
    {"fixtures": [{"id": "a", "source": "x"}] * 2},
    {"fixtures": [{"id": " ", "source": "x"}]},
])
def test_invalid_manifest(patch):
    with pytest.raises(ValidationError):
        Manifest.model_validate(dict(schema=1, dataset_sha256="a"*64,
                                     fixtures=[dict(id="a", source="x")]) | patch)


@pytest.mark.parametrize("kind", ["unparsed", "unavailable"])
def test_nonparsed_rows(kind):
    Result(id="a", status=kind, fields={})
    with pytest.raises(ValidationError):
        Result(id="a", status=kind, fields={"x": True})


@pytest.mark.parametrize("value", [float("inf"), float("nan"), [], {}])
def test_invalid_field(value):
    with pytest.raises(ValidationError):
        Result(id="a", status="parsed", fields={"x": value})


@pytest.mark.parametrize("required", [{}, {"x": "date"}, {"region": "string"}])
def test_invalid_contract(required):
    with pytest.raises(ValidationError):
        Source(owner="test", required=required, optional={"region": "string"})
