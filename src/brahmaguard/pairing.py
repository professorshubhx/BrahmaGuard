"""Assemble complete, comparable input pairs without evaluating regressions."""
from dataclasses import dataclass
from pathlib import Path

from .adapters.canonical import InputError, parse, read_bytes, rows
from .models import Contract, Fixture, Manifest, Metadata, Result


@dataclass(frozen=True)
class Pair:
    fixture: Fixture
    baseline: Result
    candidate: Result
    baseline_line: int
    candidate_line: int


@dataclass(frozen=True)
class Inputs:
    manifest: Manifest
    contract: Contract
    baseline: Metadata
    candidate: Metadata
    pairs: tuple[Pair, ...]
    hashes: dict[str, str]


def load_inputs(manifest: Path, contract: Path, baseline: Path, candidate: Path,
                *, fixtures: Path | None = None) -> Inputs:
    """Raise InputError on the first blocker. No partial pairs are returned."""
    hashes = {}

    def read(path, label):
        return read_bytes(path, label, hashes)

    plan = parse(read(manifest, "manifest.json"), Manifest, "manifest.json")
    rules = parse(read(contract, "contract.json"), Contract, "contract.json")
    expected = {f.id: f for f in plan.fixtures}
    allowed = {name: source.required.keys() | source.optional.keys()
               for name, source in rules.sources.items()}
    if any(f.source not in allowed for f in plan.fixtures):
        raise InputError("contract.json", "missing manifest source")
    if fixtures is not None:
        read(fixtures, "fixtures.jsonl")
        if hashes["fixtures.jsonl"] != plan.dataset_sha256:
            raise InputError("fixtures.jsonl", "fixture digest mismatch")

    def metadata(folder, side):
        label = f"{side}/meta.json"
        meta = parse(read(folder / "meta.json", label), Metadata, label)
        if meta.dataset_sha256 != plan.dataset_sha256:
            raise InputError(label, "dataset digest mismatch")
        return meta

    before = metadata(baseline, "baseline")
    after = metadata(candidate, "candidate")
    if before.mapping != after.mapping or before.product != after.product:
        raise InputError("candidate/meta.json", "incompatible product or mapping")

    def index(folder, side):
        label = f"{side}/results.jsonl"
        found = {}
        for number, row in rows(read(folder / "results.jsonl", label), label):
            if row.id not in expected:
                raise InputError(label, "unexpected fixture ID", number)
            if row.id in found:
                raise InputError(label, "duplicate fixture ID", number)
            if row.status == "unavailable":
                raise InputError(label, "result unavailable", number)
            if not row.fields.keys() <= allowed[expected[row.id].source]:
                raise InputError(label, "undeclared field", number)
            found[row.id] = (row, number)
        if len(found) != len(expected):
            raise InputError(label, f"missing {len(expected)-len(found)} result(s)")
        return found

    left = index(baseline, "baseline")
    right = index(candidate, "candidate")
    pairs = tuple(Pair(f, left[f.id][0], right[f.id][0], left[f.id][1], right[f.id][1])
                  for f in plan.fixtures)
    return Inputs(plan, rules, before, after, pairs, hashes)
