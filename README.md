# BrahmaGuard 0.1.0

BrahmaGuard compares two monitoring snapshots against a field contract. It reports which fixtures stopped parsing, which fields changed type or disappeared, and who owns each source. Review results offline in a printable HTML dashboard or consume the JSON report in CI.

[Installation](docs/install.md) · [Release notes](CHANGELOG.md) · [Wazuh upgrade lab](docs/upgrade.md) · [MIT license](LICENSE)

## Quick start

Extract the source archive and open PowerShell in the folder containing pyproject.toml. Use Python 3.11 or newer.

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install .
    .venv/Scripts/brahmaguard.exe --version
    .venv/Scripts/brahmaguard.exe upgrade-wazuh --out runs/replay

The bundled replay needs no Docker. Expect three version-only passes and exit code 1 because one scenario deliberately removes an optional field. Open runs/replay/remove-region/index.html to inspect the four changes.

## Compare snapshots from PowerShell

After installation, run the following from the repository root. The output directory must be new for every run.

    .venv/Scripts/brahmaguard.exe compare --manifest examples/manifest.json --contract examples/contract.json --baseline examples/baseline --candidate examples/fail --fixtures examples/fixtures.jsonl --out runs/demo-001
    $LASTEXITCODE

You can also use python -m brahmaguard.cli with the installed interpreter. Run brahmaguard compare --help for options.

The deliberate type change in examples/fail produces FAIL (2). Use examples/pass for PASS (0), examples/review for REVIEW (1), or examples/incomplete for INCOMPLETE (3). Codes 0 through 2 publish both files. Code 3 writes diagnostics to stderr and publishes no new report. Never interpret a preexisting directory as a fresh result.

Open runs/demo-001/index.html locally. Use Ctrl+P to print or save as PDF. Print styles hide navigation and retain all findings. No browser, network service or PDF dependency is required to generate the HTML and JSON.

The version 1 JSON report includes generated_at (UTC), tool_version, schema, verdict, exit_code, input hashes, baseline and candidate metadata, overall metrics, by_source and findings. Percentages use 0–100 units. Delta fields use percentage points. Raw event values are omitted. Metadata, owner names, fixture IDs and field names remain visible, so review those labels before sharing.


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

## Wazuh 4.14.12 lab

See the [export and replay guide](docs/wazuh.md) for the isolated Docker workflow and real manager snapshots from synthetic heartbeats. The [4.13.1 to 4.14.12 upgrade matrix](docs/upgrade.md) covers three version-only comparisons and two configuration changes. Run brahmaguard upgrade-wazuh --out runs/replay to replay the captured results.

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

## Industry pilot

Use the [10-day validation plan](docs/pilot.md) and [review scorecard](docs/pilot-scorecard.csv) to compare manual and assisted reviews on synthetic data.
