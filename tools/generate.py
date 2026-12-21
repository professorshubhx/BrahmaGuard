"""Rebuild synthetic fixtures and export the canonical JSON schemas."""
import json
from hashlib import sha256
from pathlib import Path

from brahmaguard.models import Contract, Manifest, Metadata, Result

ROOT = Path(__file__).resolve().parents[1]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(obj, list):
        text = "".join(json.dumps(row) + "\n" for row in obj)
    else:
        text = json.dumps(obj, indent=2) + "\n"
    path.write_bytes(text.encode())


def generate(root):
    for model in (Contract, Manifest, Metadata, Result):
        write(root / "schemas" / (model.__name__.lower() + ".json"),
              model.model_json_schema())
    base = root / "examples"
    records = [{"id": f"hb-{i:02}", "service.name": service,
                "duration_ms": i * 5, "ready": i != 0, "region": "test"}
               for i, service in enumerate(["billing", "catalog", "search", "mail"])]
    write(base / "fixtures.jsonl", records)
    digest = sha256((base / "fixtures.jsonl").read_bytes()).hexdigest()
    write(base / "manifest.json", {"schema": 1, "dataset_sha256": digest,
          "fixtures": [{"id": r["id"], "source": "heartbeat"} for r in records]})
    write(base / "contract.json", {"schema": 1, "sources": {"heartbeat": {
        "owner": "Platform team", "required": {"service.name": "string",
        "duration_ms": "integer", "ready": "boolean"}, "optional": {"region": "string"}}}})
    for name in ["baseline", "pass", "review", "fail", "incomplete"]:
        rows = [{"id": r["id"], "status": "parsed",
                 "fields": {k: v for k, v in r.items() if k != "id"}} for r in records]
        if name == "fail":
            rows[1]["fields"]["duration_ms"] = "5"
        elif name == "review":
            del rows[1]["fields"]["region"]
        elif name == "incomplete":
            rows.pop()
        elif name == "pass":
            rows.reverse()
        write(base / name / "results.jsonl", rows)
        write(base / name / "meta.json", {"schema": 1, "product": "Wazuh",
              "build": "demo", "configuration": name, "mapping": "heartbeat-v1",
              "dataset_sha256": digest, "capture": "synthetic", "space": "lab"})


if __name__ == "__main__":
    generate(ROOT)
