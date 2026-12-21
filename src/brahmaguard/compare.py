"""Pure comparison of canonical snapshots, retaining states but never field values."""
from collections import defaultdict
from itertools import chain

from .adapters.canonical import InputError
from .decision import Assessment, Finding, Metrics, Rates
from .models import Kind, Result, Source
from .pairing import Inputs, Pair

_TYPES = {str: "string", bool: "boolean", float: "number", int: "integer"}


def _state(row: Result, key: str) -> str:
    if row.status != "parsed":
        return "unparsed"
    if key not in row.fields:
        return "missing"
    value = row.fields[key]
    if value is None:
        return "null"
    if isinstance(value, str) and not value.strip():
        return "blank"
    return _TYPES[type(value)]


def _valid(state: str, kind: Kind, required: bool) -> bool:
    return (state == kind or (kind == "number" and state == "integer")
            or (not required and state == "missing"))


def _reason(state: str) -> str:
    return state if state in ("missing", "null", "blank") else "wrong type"


def _inspect(pair: Pair, spec: Source):
    left, right = pair.baseline, pair.candidate
    ident = (pair.fixture.source, pair.fixture.id, spec.owner)
    before = left.status == "parsed"
    after = right.status == "parsed"
    findings = []
    if not after:
        findings.append(Finding(*ident, None, "parsed", left.status, right.status,
                                "parse failure", "new" if before else "persistent",
                                "FAIL" if before else "REVIEW"))
    elif not before:
        findings.append(Finding(*ident, None, "parsed", left.status, right.status,
                                "parse failure", "resolved", "INFO"))

    for key, kind in chain(spec.required.items(), spec.optional.items()):
        required = key in spec.required
        old, new = _state(left, key), _state(right, key)
        was_ok, now_ok = _valid(old, kind, required), _valid(new, kind, required)
        before &= was_ok
        after &= now_ok
        if right.status != "parsed":
            continue  # One parse finding, no inferred field losses.
        args = (*ident, key, kind, old, new)
        if not required and new == "missing" and old not in ("missing", "unparsed"):
            findings.append(Finding(*args, "optional field lost", "new", "REVIEW"))
        elif not now_ok:
            persistent = old != "unparsed" and not was_ok and _reason(old) == _reason(new)
            findings.append(Finding(*args, _reason(new),
                                    "persistent" if persistent else "new",
                                    "FAIL" if required and was_ok else "REVIEW"))
        elif old == "unparsed":
            continue
        elif not was_ok:
            findings.append(Finding(*args, _reason(old), "resolved", "INFO"))
        elif not required and old != new:
            if old == "missing":
                findings.append(Finding(*args, "optional field added", "added", "INFO"))
            else:
                findings.append(Finding(*args, "optional type changed", "new", "REVIEW"))
    return before, after, findings


def compare(data: Inputs) -> Assessment:
    """Use load_inputs first. Recheck pairing so incomplete data cannot pass."""
    expected = {f.id: f.source for f in data.manifest.fixtures}
    groups = defaultdict(list)
    findings = []
    for pair in data.pairs:
        source, key = pair.fixture.source, pair.fixture.id
        if (expected.pop(key, None) != source or source not in data.contract.sources
                or any(r.id != key or r.status not in ("parsed", "unparsed")
                       for r in (pair.baseline, pair.candidate))):
            raise InputError("pairs", "invalid or unavailable pair")
        before, after, changes = _inspect(pair, data.contract.sources[source])
        issues = sum(f.severity != "INFO" for f in changes)
        groups[source].append((pair.baseline.status == "parsed", before,
                               pair.candidate.status == "parsed", after, issues, issues > 0))
        findings.extend(changes)
    if expected or not groups:
        raise InputError("pairs", "incomplete evidence")

    def summarize(source, rows):
        parsed_a, valid_a, parsed_b, valid_b, issues, affected = map(sum, zip(*rows))
        return Metrics(source, Rates(parsed_a, valid_a, len(rows)),
                       Rates(parsed_b, valid_b, len(rows)), issues, affected)

    metrics = tuple(summarize(s, groups[s]) for s in sorted(groups))
    overall = summarize(None, list(chain.from_iterable(groups.values())))
    findings.sort(key=lambda f: (f.source, f.id, f.key or ""))
    return Assessment(overall, metrics, tuple(findings))
