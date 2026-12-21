"""Generate both offline artifacts from the same versioned payload."""
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import Environment, PackageLoader, StrictUndefined, TemplateError

from .decision import Assessment, Metrics
from .pairing import InputError, Inputs


def _metrics(m: Metrics):
    data = asdict(m)
    for side in ("baseline", "candidate"):
        rates = getattr(m, side)
        data[side].update(parsed_pct=rates.parsed_pct, compliant_pct=rates.compliant_pct)
    data.update(parsed_delta_pp=m.parsed_delta_pp, compliant_delta_pp=m.compliant_delta_pp)
    return data


def build_report(inputs: Inputs, result: Assessment) -> dict:
    return {
        "schema": 1,
        "tool_version": version("brahmaguard"),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "verdict": result.verdict,
        "exit_code": result.exit_code,
        "baseline": inputs.baseline.model_dump(by_alias=True),
        "candidate": inputs.candidate.model_dump(by_alias=True),
        "hashes": inputs.hashes,
        "overall": _metrics(result.overall),
        "by_source": [_metrics(m) for m in result.by_source],
        "findings": [asdict(f) for f in result.findings],
    }


def publish(report: dict, out: Path):
    if os.path.lexists(out):
        raise InputError("output", "destination exists. Choose a new directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    env = Environment(loader=PackageLoader("brahmaguard"), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    with TemporaryDirectory(dir=out.parent, prefix=".bg-") as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        with (stage / "report.json").open("w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        try:
            env.get_template("assessment.html").stream(**report).dump(
                str(stage / "index.html"), encoding="utf-8")
        except TemplateError:
            raise InputError("output", "HTML rendering failed") from None
        if os.path.lexists(out):
            raise InputError("output", "destination exists. Choose a new directory")
        stage.rename(out)
