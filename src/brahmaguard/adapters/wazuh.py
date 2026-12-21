"""Pinned, disposable Wazuh logtest lab for BrahmaGuard's benign examples."""
import json
import os
import subprocess
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from ..models import Metadata, Result
from .canonical import InputError, read_bytes

DEFAULT = "4.14.12"
IMAGES = {
    "4.13.1": "wazuh/wazuh-manager@sha256:c14555ff9422b55a36c5e13ecedd84146ba1f583ef1bd78f8528acad9541d169",
    DEFAULT: "wazuh/wazuh-manager@sha256:f7886406c49da4aa4fe3636f3e9e2d564c8b97c45e72c28d6c73f011114a2290",
}
JSON = "432e0afe09852a8ebe170850c49ba8f65f37c806428658106bf0ddb63f6f7156"
TEXT = "e63af6b6da8d3ae378cbf41719402e29c07037a8f741cd6caf48ecee3ad76e5c"
PROFILES = {"json": JSON, "basic": TEXT, "extended": TEXT}


def capture(profile, data, distro, build):
    script = files("brahmaguard.adapters").joinpath("lab.sh").read_text(encoding="utf8")
    prefix = ["wsl.exe", "-d", distro, "--exec"] if distro else []
    cmd = prefix + [
        "docker", "run", "--rm", "--pull=never", "--network=none", "-i",
        "--memory=1536m", "--pids-limit=256", "--cpus=2", "--security-opt=no-new-privileges",
        "--entrypoint", "/usr/bin/timeout", IMAGES[build], "60", "/bin/bash", "-c", script,
        "lab", profile, build,
    ]
    try:
        return subprocess.run(cmd, input=data, capture_output=True, check=True,
                              timeout=90).stdout
    except (OSError, subprocess.SubprocessError):
        raise InputError("wazuh", "lab failed. Check Docker, WSL and pinned image availability") from None


def normalize(raw, profile):
    """Only retain mapped values. Missing identity or decoder is unavailable evidence."""
    records = []
    try:
        lines = raw.splitlines()
        if len(lines) != 4:
            raise ValueError
        for index, line in enumerate(lines):
            decoder, fields = json.loads(line)
            is_json = profile == "json"
            if decoder != ("json" if is_json else "bg_heartbeat"):
                raise ValueError
            key = fields["id" if is_json else "bg_id"]
            if key != f"hb-{index:02}":
                raise ValueError
            selected = {k: fields[k] for k in ("duration_ms", "ready", "region") if k in fields}
            if is_json:
                if "name" in fields.get("service", {}):
                    selected["service.name"] = fields["service"]["name"]
            elif "service_name" in fields:
                selected["service.name"] = fields["service_name"]
            records.append(Result(id=key, status="parsed", fields=selected))
    except (ValueError, TypeError, KeyError, RecursionError):
        raise InputError("wazuh", "incomplete or unexpected decoder evidence") from None
    return records


def export(profile: str, fixtures: Path, out: Path, distro: str | None = None,
           build: str = DEFAULT):
    if build not in IMAGES:
        raise InputError("wazuh", "unsupported manager build")
    if os.path.lexists(out):
        raise InputError("output", "destination exists")
    hashes = {}
    data = read_bytes(fixtures, "fixtures", hashes)
    if hashes["fixtures"] != PROFILES[profile]:
        raise InputError("fixtures", "expected matching bundled heartbeat file with LF endings")
    records = normalize(capture(profile, data, distro, build), profile)
    meta = Metadata(schema=1, product="Wazuh", build=build, configuration=profile,
                    mapping="heartbeat-logtest-v1", dataset_sha256=hashes["fixtures"],
                    capture="logtest / synthetic fixtures", space="isolated Docker")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".bg-") as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        (stage / "meta.json").write_bytes((meta.model_dump_json(by_alias=True, indent=2)+"\n").encode())
        (stage / "results.jsonl").write_bytes(
            "".join(r.model_dump_json()+"\n" for r in records).encode())
        if os.path.lexists(out):
            raise InputError("output", "destination exists")
        stage.rename(out)
