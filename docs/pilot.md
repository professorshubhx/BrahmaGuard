# BrahmaGuard v0.1.0 | Industry pilot validation plan

**Decision after 10 working days** — Should a Wazuh team trial BrahmaGuard alongside its existing change review process for a further month? The pilot does not authorize a production upgrade.

## Participants and boundaries

Invite two teams, ideally one internal SOC and one managed service provider. Each supplies a Wazuh engineer and a change reviewer. A coordinator maintains the answer key and records exceptions. If only one team participates, report a single-team feasibility study.

Use a disposable lab with local Docker, Python 3.11 and the two pinned Wazuh images in [the upgrade guide](upgrade.md). Use the bundled synthetic heartbeats only for live capture. Keep the production SIEM disconnected. No customer records, private hostnames, credentials or raw production events belong in the pilot or public issues. Review even synthetic report labels before sharing. Each team keeps its own run folders and agrees a deletion date before starting.

## Schedule

| Day | Owner | Activity and evidence |
|---|---|---|
| 1 | Coordinator | Record participants, usual review procedure, time budget and agreed decision criteria. Freeze v0.1.0 and verify artifact checksums. |
| 2 | Engineer | Install from the release. Record OS, Python, Docker and image digests. Run offline replay and save summary.json. |
| 3 | Engineer | Run the live matrix twice into fresh directories. Record elapsed time separately for downloads, setup and each run. Compare outcomes and normalized snapshots across runs. |
| 4 | Coordinator | Prepare equivalent synthetic case packs with neutral filenames. Freeze expected results before review. Keep reference answers separate. |
| 5–6 | Reviewers | Compare the usual manual process with tool-assisted review. Swap case packs and reverse the order for the second reviewer. Record independent decisions before discussion. |
| 7 | Engineer | Repeat disputed cases from a clean installation. Distinguish capture, contract, comparison and interpretation errors. |
| 8 | Change reviewer | Draft a change ticket using only the report. Record missing evidence, confusing labels and owner-routing errors. |
| 9 | Coordinator | Reconcile answers, compute paired time differences and classify failures. Review the results with each team. |
| 10 | Sponsor | Record go, revise or stop with reasons, owners and dates. Keep only agreed sanitized evidence. |

## Reference cases

Use the same Wazuh string contract on both sides of the live matrix. A field-presence check does not establish whether a string represents the correct business value.

| Scenario | Expected | Required evidence |
|---|---|---|
| 4.13.1 to 4.14.12, unchanged JSON, basic and extended profiles | PASS for each | Four parsed fixtures per profile and zero findings |
| Basic to extended during upgrade | PASS | Four informational region additions |
| Extended to basic during upgrade | REVIEW | Four lost optional region fields. No version-only regression |
| Synthetic examples/pass with reversed rows | PASS | Four matched IDs |
| Synthetic examples/review | REVIEW | Missing optional region on hb-01 |
| Synthetic examples/fail | FAIL | Required duration_ms on hb-01 changed from integer to string |
| Synthetic examples/incomplete | INCOMPLETE | Exit 3 and no new report folder |

Use [the installation guide](install.md) and [CLI examples](../README.md). The combined matrix returns 1 by design. Its version-only exit code should be 0. Treat the four synthetic cases as controls, not observed Wazuh defects.

## Scorecard

Record one row per reviewer and case in [the scorecard](pilot-scorecard.csv). Use an anonymous team code. Record active preparation and review minutes separately, including retries. Record elapsed machine time separately. Keep the answer key hidden until decisions are locked.

- Correctness = correct verdicts / completed case decisions. Also report issue-level counts for missed required failures, incorrect flags and incomplete evidence incorrectly passed.
- Reproducibility = matching scenario verdicts and finding sets / repeated scenarios. Exclude timestamps. Investigate any snapshot difference.
- Time saved per matched pair = manual active minutes minus assisted active minutes. Report median paired savings, absolute minutes and sample count. Report setup and download overhead separately. Do not count repeated fixture rows as independent customers.
- Usability = reviewers who identify the changed field, fixture and owner unaided / reviewers assigned the failing case. Ask what would prevent attaching the report to a real change ticket.

## Proposed decision criteria

Stop on accidental data exposure, a false pass on incomplete evidence or a missed seeded required regression. Preserve minimal diagnostics privately. Resolve the cause before resuming.

Advance to a supervised trial only if all nine reference cases match the answer key on both runs, no stop condition occurs, at least three of four reviewers identify the failing field and owner unaided, and median paired active time falls by at least 20% across at least eight matched reviews. With fewer participants or inconclusive evidence, extend validation. Otherwise revise and retest.

These thresholds are proposed pilot criteria. No industry results have been collected. This sample cannot establish performance on production workloads, in-place migrations or detection effectiveness.
