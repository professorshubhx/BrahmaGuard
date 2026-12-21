from dataclasses import replace
from pathlib import Path

import pytest

from brahmaguard.compare import compare
from brahmaguard.pairing import InputError, load_inputs

ROOT = Path(__file__).resolve().parents[1] / "examples"


def sample(name="pass"):
    return load_inputs(ROOT / "manifest.json", ROOT / "contract.json",
                       ROOT / "baseline", ROOT / name)


@pytest.mark.parametrize("folder,verdict,code,compliant", [
    ("pass", "PASS", 0, 4), ("review", "REVIEW", 1, 4), ("fail", "FAIL", 2, 3),
])
def test_examples(folder, verdict, code, compliant):
    data = sample(folder)
    result = compare(data)
    assert (result.verdict, result.exit_code) == (verdict, code)
    assert result.overall.candidate.compliant == compliant
    assert result.overall.baseline.parsed_pct == 100
    assert result.overall.candidate.compliant_pct == compliant * 25
    assert result == compare(replace(data, pairs=data.pairs[::-1]))
    assert "billing" not in repr(result)


@pytest.mark.parametrize("key,value,state", [
    ("ready", 0, "integer"), ("duration_ms", False, "boolean"),
    ("duration_ms", 1.0, "number"), ("service.name", " \t", "blank"),
    ("service.name", None, "null"), ("duration_ms", "private-marker", "string"),
])
def test_invalid_required(key, value, state):
    data = sample()
    data.pairs[0].candidate.fields[key] = value
    result = compare(data)
    finding, = result.findings
    assert result.verdict == "FAIL"
    assert (finding.key, finding.candidate, finding.disposition) == (key, state, "new")
    assert finding.owner == "Platform team"
    assert "private-marker" not in repr(result)


@pytest.mark.parametrize("old,new,verdict,disposition", [
    (1, None, "FAIL", "new"), (None, None, "REVIEW", "persistent"),
    (None, "1", "REVIEW", "new"), ("1", 0, "PASS", "resolved"),
])
def test_required_transitions(old, new, verdict, disposition):
    data = sample()
    pair = data.pairs[0]
    pair.baseline.fields["duration_ms"] = old
    pair.candidate.fields["duration_ms"] = new
    result = compare(data)
    assert result.verdict == verdict
    assert result.findings[0].disposition == disposition


def unparsed(row):
    row.status = "unparsed"
    row.fields = {}


@pytest.mark.parametrize("old,new,verdict,delta", [
    (True, False, "FAIL", -25), (False, False, "REVIEW", 0),
    (False, True, "PASS", 25),
])
def test_parse_transitions(old, new, verdict, delta):
    data = sample()
    if not old:
        unparsed(data.pairs[0].baseline)
    if not new:
        unparsed(data.pairs[0].candidate)
    result = compare(data)
    finding, = result.findings
    assert finding.key is None
    assert result.verdict == verdict
    assert result.overall.parsed_delta_pp == delta
    assert result.overall.compliant_delta_pp == delta


def test_recovered_parse_with_unknown_prior_field():
    data = sample()
    unparsed(data.pairs[0].baseline)
    del data.pairs[0].candidate.fields["ready"]
    result = compare(data)
    assert result.verdict == "REVIEW"
    assert result.overall.issues == 1
    assert result.overall.compliant_delta_pp == 0


def test_multiple_issues_and_offsetting_improvement():
    data = sample()
    del data.pairs[0].candidate.fields["service.name"]
    del data.pairs[0].candidate.fields["region"]
    del data.pairs[1].baseline.fields["ready"]
    result = compare(data)
    assert result.verdict == "FAIL"
    assert result.overall.compliant_delta_pp == 0
    assert (result.overall.issues, result.overall.affected_fixtures) == (2, 1)
    assert [f.key for f in result.findings] == ["region", "service.name", "ready"]
    assert result.findings[-1].disposition == "resolved"


def test_optional_change_with_compatible_numbers():
    data = sample()
    data.contract.sources["heartbeat"].optional["cost"] = "number"
    data.pairs[0].baseline.fields["cost"] = 0
    data.pairs[0].candidate.fields["cost"] = 0.5
    result = compare(data)
    assert result.verdict == "REVIEW"
    assert result.overall.candidate.compliant == 4
    assert result.overall.baseline.compliant == 4


def test_optional_invalid_lost():
    data = sample("review")
    data.pairs[1].baseline.fields["region"] = None
    result = compare(data)
    assert result.verdict == "REVIEW"
    assert result.findings[0].reason == "optional field lost"


def test_optional_addition():
    data = sample()
    del data.pairs[0].baseline.fields["region"]
    result = compare(data)
    assert result.verdict == "PASS"
    assert result.findings[0].disposition == "added"
    assert result.overall.issues == 0


def test_weighted_sources():
    data = sample("fail")
    data.contract.sources["alpha"] = data.contract.sources["heartbeat"]
    data.manifest.fixtures[0].source = "alpha"
    result = compare(data)
    first, second = result.by_source
    assert (first.source, second.source) == ("alpha", "heartbeat")
    assert first.candidate.expected == 1
    assert second.compliant_delta_pp == pytest.approx(-100/3)
    assert result.overall.compliant_delta_pp == -25


def test_incomplete_never_passes():
    data = sample()
    for pairs in ((), data.pairs[:-1], data.pairs + data.pairs[:1]):
        with pytest.raises(InputError):
            compare(replace(data, pairs=pairs))
    data.pairs[0].candidate.status = "unavailable"
    with pytest.raises(InputError):
        compare(data)
