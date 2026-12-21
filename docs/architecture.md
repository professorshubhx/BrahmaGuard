# BrahmaGuard | MVP architecture and implementation roadmap

**Version 0.1 · Design proposal · Offline Wazuh comparison**

## 1. The release decision

A SOC engineer preparing a Wazuh change needs to know whether the proposed environment still produces the normalized data that their team requires. The engineer runs the same approved, sanitized, benign fixtures in two test environments, imports the results, and attaches a comparison report to a change ticket. A human owns the deployment decision.

**First demo.** Two test configurations process four synthetic service heartbeat records. The candidate changes a required numeric field into a string for one source. Show the affected fixture, expected type, observed type and source owner. Re-import corrected results and show a passing report. Remove a result and demonstrate that incomplete evidence cannot pass.

**Scope.** One operator, one computer, two snapshots, one explicit field contract. Compare single-event parsing and normalization. No production connection, credentials, automatic deployment, raw log storage, rule effectiveness claims, response automation, multi-event correlation, AI, or hosted service. A pass applies only to the stated fixtures and contract. It does not establish monitoring coverage or authorize release.

## 2. Architecture

```text
Outside BrahmaGuard                    Local process, no network required

Approved fixture manifest ───────────┐
Baseline lab → exported results ─────┤    Versioned       Pairing and
Candidate lab → exported results ────┼──► readers ──────► completeness
Field contract ──────────────────────┘    and validation      │
                                                              ▼
                                                    Field comparisons
                                                              │
                                                              ▼
                                                    Decision + evidence
                                                      │       │       │
                                                    JSON    HTML    exit code
```

Build a Python 3.11 package distributed as a wheel. Use argparse for commands, Pydantic v2 strict models for input boundaries, standard library collections for pairing, Jinja2 with HTML autoescaping for the report, and pytest for tests. Pin release dependencies. Use an in-memory index by fixture ID. A proposed limit of 10,000 records per side and 25 MiB per result file bounds the first release. Benchmark before advertising capacity.

No database or server is needed for the first decision. A run directory is the unit of history. A later API can call the same comparison function. Keep the core independent of paths, templates, Wazuh labels, clock and network.

| Proposed module under src/brahmaguard | Responsibility | Output |
|---|---|---|
| cli.py | Validate arguments, enforce limits, coordinate writes | Process status and short summary |
| models.py | Strict versioned schemas and enums | Typed snapshots, contract and manifest |
| adapters/canonical.py | Read local JSON and JSON Lines | Validated rows with line numbers |
| adapters/wazuh.py | Map a documented, tested export format when available | Same rows or explicit unsupported-format error |
| pairing.py | Verify provenance and join both sides to the manifest | Complete pairs or blocking diagnostics |
| compare.py | Evaluate each side independently and compare | Ordered observations |
| decision.py | Apply precedence and calculate counts | One immutable result |
| reports.py | Serialize that result twice | report.json and index.html |

### Wazuh boundary

Start with manually prepared canonical files. Verify one exact Wazuh build with two lab configurations before claiming compatibility. Record the build, test space, export method and configuration labels. Never infer failure from a field a tool did not expose. Mark that result unavailable. Compare across builds only after validating both mappings. A native adapter is optional for v0.1.

[Wazuh Log test documentation](https://documentation.wazuh.com/current/user-manual/capabilities/log-data-collection/log-data-analysis.html) describes normalization and separate detection selection. Capture normalized data only. The [reported change in testing interfaces](https://github.com/wazuh/wazuh/issues/40933) is a compatibility warning, not a guarantee about any installed build. The [historical decoder report](https://github.com/wazuh/wazuh/issues/25536) motivates checking normalized output across changes.

## 3. Input contract

Use UTF-8. Reject unsupported schema versions, unexpected properties, duplicate JSON keys, duplicate IDs, invalid types and non-finite numbers. All examples below describe one small run. The files are proposed interfaces.

**manifest.json** lists the complete expected population. Assign stable IDs before processing. The dataset digest references the exact sanitized fixture file used on both sides. The repeated a characters below are a placeholder.

```json
{"schema":1,"dataset_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","fixtures":[{"id":"hb-01","source":"heartbeat"}]}
```

**contract.json** defines the approved canonical keys for each source. Match keys literally, including dots. Every manifest source needs at least one required field. Allowed types are string, integer, number and boolean. A boolean is never an integer. Integer satisfies number. Null and blank strings are invalid for declared fields. Zero and false are valid. Optional fields may be absent.

```json
{"schema":1,"sources":{"heartbeat":{"owner":"Platform team","required":{"service.name":"string","duration_ms":"integer"},"optional":{"region":"string"}}}}
```

**baseline/meta.json** and **candidate/meta.json** record provenance. Use the same mapping revision for both snapshots. A mapping revision specifies how source fields map to canonical names and must preserve original primitive types. Never coerce strings to numbers.

```json
{"schema":1,"product":"Wazuh","build":"demo","configuration":"before","mapping":"heartbeat-v1","dataset_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","capture":"synthetic","space":"lab"}
```

**results.jsonl** in each snapshot contains one row per expected ID, including unsuccessful outcomes. Here the first line belongs in baseline and the second in candidate. Set candidate configuration to after.

```jsonl
{"id":"hb-01","status":"parsed","fields":{"service.name":"catalog","duration_ms":12}}
{"id":"hb-01","status":"parsed","fields":{"service.name":"catalog","duration_ms":"12"}}
```

A row status is parsed, unparsed or unavailable. The latter two require an empty fields object. Unparsed means the lab confirmed parsing failed. Unavailable means capture failed or the output cannot be interpreted. Restrict field keys to the contract allowlist. Exporters must omit raw events, identifiers of real people and secrets. Compare presence and types only. Values, semantic equivalence and undeclared fields remain outside the claim.

## 4. Decision logic

1. Validate all files before producing any release decision. Require identical dataset digests and mapping revisions. The digest is a provenance assertion when the fixture file is absent, not proof of execution.
2. Require a nonempty manifest and exact ID sets on both sides. Reject missing, duplicate, unexpected or unavailable rows. Join by ID, never line order.
3. For each pair, compare parse status. If both are parsed, evaluate each declared key independently. Compare the violations on each side by fixture, key and reason. Avoid counting every missing field when an entire record failed parsing.
4. Apply the highest priority outcome below. List all findings from valid pairs in complete runs. Keep new, persistent and resolved findings separate. Improvements never cancel regressions.

| Priority | Result | Exit | Trigger |
|---|---|---|---|
| 1 | INCOMPLETE | 3 | Invalid input, missing evidence, incompatible snapshots or operational failure |
| 2 | FAIL | 2 | Parsed becomes unparsed, or a required key valid on baseline becomes invalid |
| 3 | REVIEW | 1 | Persistent parsing failure, other candidate contract violation, lost optional key, or changed optional type |
| 4 | PASS | 0 | No higher condition. Resolved issues and valid additions are informational |

When baseline is unparsed and candidate parses, flag any remaining candidate violations for review. A previously invalid required field that remains invalid always needs review. If an invalid optional field disappears, treat it as a lost optional field. For incomplete runs print diagnostics without a pass/fail verdict on compatibility. Reserve exit 3 for argument errors as well. Configure argparse accordingly.

**Metrics.** For each source and overall, show parsed rows / expected rows and fully compliant rows / expected rows on each side. Fully compliant means parsed with all required keys valid and any present optional keys valid. Show distinct affected fixture count separately from issue count. Compute percentage point differences from unrounded ratios. Never calculate complete-run metrics on incomplete evidence.

## 5. Operator experience

Proposed command, available after implementation:

```text
brahmaguard compare --manifest manifest.json --contract contract.json --baseline baseline --candidate candidate --out runs/change-001
```

The first line should answer the change question. Example for the single pair above:

```text
FAIL | 1 of 1 fixtures regressed | 1 new required-field violation
heartbeat / hb-01 / duration_ms | expected integer | baseline integer | candidate string
Owner: Platform team
```

The HTML report opens locally, works without JavaScript and prints cleanly. Show verdict, compared builds and configurations, scope, affected sources, findings, improvements and limitations in that order. Give reviewers an action for each finding, such as confirming a mapping change with the owner and repeating the test. No automatic edits.

JSON is the integration contract. Include schema version, tool version, UTC run time, input file digests, metadata, verdict, metrics and findings. Each finding records ID, source, owner, key, reason, baseline state, candidate state and disposition. Sort by source, ID and key. Omit values and original records, including from errors. Escape untrusted text in HTML. Keep CSS local. Do not copy input files to reports.

Write to a fresh sibling temporary directory and rename after both outputs succeed. Refuse an existing output directory. On incomplete evidence, emit diagnostics only, with a nonzero exit status. On write failure use stderr. Never silently reuse an old report. The operator retains or removes run folders according to local policy.

## 6. Step-by-step implementation roadmap

Planning estimate for one developer with a working test lab. Each step depends on the preceding deliverable. Re-estimate after the lab check.

| Step | Time | Work and deliverable | Exit test |
|---|---|---|---|
| 1. Check feasibility | Day 1 | Choose one installed Wazuh build. Capture benign examples from two lab configurations. Document which normalized fields and types can be observed. | Match each result to its fixture. If type information is missing, block that mapping and continue with synthetic fixtures only. |
| 2. Define fixtures | Day 2 | Create the package, lock dependencies, specify JSON schemas and commit synthetic passing, failing, review and incomplete examples. | Each example has a written expected result. No production data is present. |
| 3. Implement readers | Days 3–4 | Validate schemas, size limits, source coverage, manifest and provenance. Add errors with filename, line and reason. | Duplicate IDs, invalid rows, unknown status, blank manifest and mismatched datasets all exit 3. |
| 4. Build the comparison engine | Days 5–6 | Implement pairing, typed checks, parse transitions, optional fields, classification and metrics as pure functions. | All decision tests below pass regardless of record order. |
| 5. Deliver the CLI | Day 7 | Wire the compare command, status codes, JSON output and fresh-directory writes. | Run four synthetic examples from a clean environment. Assert exit codes and compare expected JSON excluding timestamps. |
| 6. Build the report | Days 8–9 | Render printable HTML from the JSON result model. Add owner grouping, before/after counts and evidence limitations. | HTML and JSON agree. Special characters display as text. A marker embedded in a field value never appears in outputs. |
| 7. Validate against Wazuh | Days 10–11 | Convert the approved lab captures to canonical files. Document the manual mapping and review every field against the original lab output. | A second person can reproduce a known format change and a corrected run. Without lab evidence label the build a synthetic preview. |
| 8. Package and pilot | Day 12 | Build the wheel, provide a quick start, run on Windows and Linux, benchmark the proposed maximum and pilot with a SOC reviewer. | Reviewer identifies the changed field and owner without opening raw data. Record review time, disagreements and unsupported inputs. |

### Minimum acceptance suite

| Case | Expected outcome |
|---|---|
| Same valid rows in a different order | PASS, no changes |
| Required integer becomes a string, null or absent | FAIL for each variant |
| Parsed record becomes unparsed | FAIL, one parse finding |
| Both sides unparsed | REVIEW |
| Same required field invalid in both | REVIEW |
| Optional field removed | REVIEW |
| Previously invalid field corrected with no other issues | PASS with improvement |
| One improvement and one new required failure | FAIL |
| Different fixture sets, unavailable row or mapping mismatch | INCOMPLETE |
| Zero, false and blank string | Preserve first two with correct types, reject blank as invalid |
| Empty dataset, malformed JSON or output collision | Exit 3, no stale verdict |
| Untrusted markup in labels and private marker in values | Escaped labels, no marker in either report |

## 7. Pilot decision and future scope

Compare the same upgrade review using the team's current process and BrahmaGuard. Record preparation time as well as review time. Ask the engineer to independently classify the seeded changes. A useful pilot must catch every agreed required regression in that dataset, produce no passing verdict on incomplete evidence, and reduce total work or expose an issue the manual review missed. One pilot does not establish general accuracy.

If preparing snapshots consumes more time than review saves, prioritize a supported export adapter. If reviewers dispute the results, refine the contract and evidence first. Add a database, multi-user dashboard or second SIEM only when pilot feedback demonstrates a need.
