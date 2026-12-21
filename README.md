# BrahmaGuard

Offline comparison of normalized SIEM test results. Phase 2 adds validated snapshot loading and ID-based pairing to the input models, schemas and synthetic data. Phase 3 adds field comparison, metrics and release decisions. The CLI is a future milestone. See [architecture](docs/architecture.md).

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

[Manifest](examples/manifest.json) maps four synthetic heartbeat IDs to the [contract](examples/contract.json). Compare each folder with examples/baseline. Tests verify the data changes and expected outcomes.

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

## Phase 3 comparison API

Continue from the input example above. No CLI or report renderer is required.

```python
from brahmaguard.compare import compare

result = compare(inputs)
print(result.verdict, result.exit_code)
print(result.overall.compliant_delta_pp)
for finding in result.findings:
    print(finding.id, finding.key, finding.baseline, finding.candidate, finding.severity)
```

For the fail example expect FAIL, code 2, a drop of 25 percentage points, and one duration_ms change from integer to string on hb-01. Findings use type and presence labels only. Fields are compared by literal key. Changes between valid values of the same type are outside scope.

- FAIL (2) takes precedence for a newly unparsed row or a previously valid required field becoming invalid.
- REVIEW (1) covers persistent failures, remaining contract violations and lost or changed optional fields. A corrected invalid field is informational.
- PASS (0) allows improvements and valid optional additions. No finding offsets another.
- INCOMPLETE (3) raises InputError instead of returning metrics. Always start with load_inputs and leave validated inputs unchanged.

Overall and per-source rates use all expected fixtures as the denominator. Percentage point differences are candidate minus baseline. Compliance requires parsing and all required and present optional fields to be valid. A lost optional field may therefore require review even at 100% compliance. Issues count REVIEW and FAIL findings. Affected fixtures count each such row once. Results are sorted by source, fixture ID and field. The assessment describes only the supplied fixtures and does not authorize deployment.
