# BrahmaGuard

Offline comparison of normalized SIEM test results. Phase 1 provides strict input models, machine-readable schemas and reproducible synthetic data. The comparison engine and CLI are future milestones. See [architecture](docs/architecture.md).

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
