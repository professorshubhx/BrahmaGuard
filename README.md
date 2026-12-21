# BrahmaGuard

Offline comparison of normalized SIEM test results. Phase 2 adds validated snapshot loading and ID-based pairing to the input models, schemas and synthetic data. The comparison engine and CLI are future milestones. See [architecture](docs/architecture.md).

## Run on this workstation

From this repository in PowerShell, use the existing isolated Python environment.

    ../../work/venv/Scripts/python.exe -m pytest -q

## Fresh development environment

Use Python 3.11. From the repository root in PowerShell run

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -r requirements-dev.txt
    .venv/Scripts/python.exe -m pip install --no-build-isolation --no-deps -e .
    .venv/Scripts/python.exe -m pytest -q

On Linux use python3.11 and .venv/bin/python. The pinned dependencies were tested on Windows only.

## Example data

[Manifest](examples/manifest.json) maps four synthetic heartbeat IDs to the [contract](examples/contract.json). Compare each folder with examples/baseline. These outcomes are expectations for the future engine. Tests currently verify the underlying data changes.

| Candidate | Expected | Evidence |
|---|---|---|
| pass | PASS | Identical rows in reverse order |
| review | REVIEW | hb-01 loses optional region |
| fail | FAIL | hb-01 duration_ms changes from integer to string |
| incomplete | INCOMPLETE | hb-03 missing |

Run python tools/generate.py with the environment interpreter to overwrite generated examples and schemas. The digest covers exact fixture bytes including LF endings. Runtime checks in src/brahmaguard/models.py additionally enforce ID uniqueness, disjoint declarations and empty fields on nonparsed rows. A row with a changed primitive type is valid evidence. The later comparison engine will assess it against the contract.

## Wazuh lab handoff

No Wazuh build has been verified. Before claiming compatibility, record the exact lab build, space, configurations and export method. Process the same benign heartbeat fixtures on each side. Confirm each ID can be matched and the original types including zero and false are observable. Record unavailable results explicitly when evidence is missing. Check the mapping against both original exports. Store private lab material outside version control in local/. Do not put real events in examples/.

## Phase 2 input API

From the repository root with the package installed, run this Python example.

```python
from pathlib import Path
from brahmaguard.pairing import InputError, load_inputs

base = Path("examples")
try:
    inputs = load_inputs(base / "manifest.json", base / "contract.json",
                         base / "baseline", base / "fail",
                         fixtures=base / "fixtures.jsonl")
except InputError as exc:
    print(exc.verdict, exc)
    raise SystemExit(exc.exit_code)
print(len(inputs.pairs), "pairs ready for comparison")
```

The fail example loads successfully because a changed field type is evidence. The incomplete example raises InputError. The loader never assigns a pass or fail verdict. Pairs follow manifest order and retain both one-based JSONL line numbers. Each results file must contain exactly one JSON object per line and one row per expected ID. Unparsed rows are retained. Unavailable rows block comparison.

All files use UTF-8 and a 25 MiB per-file limit. Each snapshot supports up to 10,000 rows. Both sides must use the same product, mapping and manifest dataset digest. Supplying fixtures verifies the exact file digest. Without that optional argument only the declared digests are checked. Neither method proves lab execution. Inputs.hashes records the files read.

InputError exposes file, line (when known), reason, verdict and exit_code. Labels use logical filenames so diagnostics do not echo private paths or record contents. Fix the first reported issue and run again. The loader does not modify source files.
