"""Immutable assessment results. Only validated, complete snapshots reach this layer."""
from dataclasses import dataclass
from typing import Literal

Severity = Literal["INFO", "REVIEW", "FAIL"]


@dataclass(frozen=True)
class Finding:
    source: str
    id: str
    owner: str
    key: str | None
    expected: str
    baseline: str
    candidate: str
    reason: str
    disposition: Literal["new", "persistent", "resolved", "added"]
    severity: Severity


@dataclass(frozen=True)
class Rates:
    parsed: int
    compliant: int
    expected: int

    @property
    def parsed_pct(self) -> float:
        return 100 * self.parsed / self.expected

    @property
    def compliant_pct(self) -> float:
        return 100 * self.compliant / self.expected


@dataclass(frozen=True)
class Metrics:
    source: str | None
    baseline: Rates
    candidate: Rates
    issues: int
    affected_fixtures: int

    @property
    def parsed_delta_pp(self) -> float:
        return 100 * (self.candidate.parsed - self.baseline.parsed) / self.baseline.expected

    @property
    def compliant_delta_pp(self) -> float:
        return 100 * (self.candidate.compliant - self.baseline.compliant) / self.baseline.expected


@dataclass(frozen=True)
class Assessment:
    overall: Metrics
    by_source: tuple[Metrics, ...]
    findings: tuple[Finding, ...]

    @property
    def exit_code(self) -> int:
        return decide(self.findings)

    @property
    def verdict(self) -> str:
        return ("PASS", "REVIEW", "FAIL")[self.exit_code]


def decide(findings: tuple[Finding, ...]) -> int:
    priority = {"INFO": 0, "REVIEW": 1, "FAIL": 2}
    return max((priority[f.severity] for f in findings), default=0)
