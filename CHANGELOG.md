# Release notes

## v0.1.0

First MVP release. Python 3.11+, MIT.

- Compare canonical JSON and JSONL snapshots by fixture ID, with versioned contracts and explicit incomplete-input handling.
- Review source metrics, field-level regressions, improvements and owners in printable HTML and JSON.
- Run the five-scenario Wazuh 4.13.1 to 4.14.12 replay, or capture fresh snapshots with isolated Docker containers.
- Check the installed build with brahmaguard --version.

### Acceptance criteria and limits

The three unchanged heartbeat configurations should pass. Adding region is informational. Removing it triggers REVIEW for all four fixtures. The entire matrix therefore returns 1. Separate examples cover required-field failure and missing evidence.

The live exporter supports the two pinned manager versions and bundled synthetic heartbeats only. The lab compares independent containers. It does not test in-place migration, rule effectiveness or production environments. The field contract checks presence and primitive types. The HTML print view supports browser PDF export. Direct PDF generation is outside this release.

See [installation](docs/install.md) and [the upgrade guide](docs/upgrade.md).
