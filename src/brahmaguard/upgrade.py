"""Repeatable upgrade comparisons for the bundled heartbeat fixtures."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .adapters import wazuh
from .compare import compare
from .pairing import InputError, load_inputs
from .reports import build_report, publish

OLD, NEW = "4.13.1", "4.14.12"
SCENARIOS = (
    ("json", "json", "json"),
    ("basic", "basic", "basic"),
    ("extended", "extended", "extended"),
    ("add-region", "basic", "extended"),
    ("remove-region", "extended", "basic"),
)


def run_matrix(examples: Path, out: Path, live=False, distro=None):
    if os.path.lexists(out):
        raise InputError("output", "destination exists")
    if distro and not live:
        raise InputError("wsl", "use --live to run containers")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".bg-") as tmp:
        stage = Path(tmp) / "upgrade"
        stage.mkdir()
        roots = {OLD: examples / "wazuh" / OLD, NEW: examples / "wazuh"}
        if live:
            for build in roots:
                roots[build] = stage / "captures" / build
                for profile in wazuh.PROFILES:
                    filename = "fixtures.jsonl" if profile == "json" else "heartbeat.txt"
                    wazuh.export(profile, examples / filename, roots[build] / profile,
                                 distro, build)

        results = []
        for name, before, after in SCENARIOS:
            is_json = before == "json"
            inputs = load_inputs(
                examples / ("manifest.json" if is_json else "heartbeat-manifest.json"),
                examples / "wazuh-contract.json", roots[OLD] / before, roots[NEW] / after,
                fixtures=examples / ("fixtures.jsonl" if is_json else "heartbeat.txt"))
            for meta, version, profile in ((inputs.baseline, OLD, before),
                                           (inputs.candidate, NEW, after)):
                if (meta.product != "Wazuh" or meta.build != version
                        or meta.configuration != profile
                        or meta.dataset_sha256 != wazuh.PROFILES[profile]
                        or meta.mapping != "heartbeat-logtest-v1"):
                    raise InputError(name, "unexpected snapshot provenance")
            result = compare(inputs)
            publish(build_report(inputs, result), stage / name)
            results.append(dict(scenario=name, baseline=before, candidate=after,
                                configuration_changed=before != after,
                                verdict=result.verdict, exit_code=result.exit_code,
                                fixtures=len(inputs.pairs), issues=result.overall.issues,
                                findings=len(result.findings)))

        summary = dict(schema=1, mode="live" if live else "replay", baseline=OLD,
                       candidate=NEW, images=wazuh.IMAGES, scenarios=results,
                       version_only_exit_code=max(r["exit_code"] for r in results
                                                  if not r["configuration_changed"]),
                       exit_code=max(r["exit_code"] for r in results))
        (stage / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        if os.path.lexists(out):
            raise InputError("output", "destination exists")
        stage.rename(out)
        return summary
