# Wazuh 4.14.12 heartbeat lab

## Verified scope

BrahmaGuard runs the official Linux amd64 manager image in a disposable Docker container per export. Tested on Windows through Docker Engine in WSL 2. Only wazuh-db and wazuh-analysisd are started. No agent, indexer, dashboard, external API or production server is needed. The container has no external network, published ports or host mounts. The runner supplies input over stdin and reads mapped results from stdout. It limits CPU, memory, process count and runtime. Docker removes each container on exit. The downloaded image remains cached.

This is a fixed test of normalization on synthetic input, not an upgrade certification. Both configurations use the same Wazuh release. The exporter accepts only the two exact bundled fixture digests. It uses the WazuhLogtest Python implementation shipped in that image and checks the reported version. This internal interface and the image startup layout may change across releases. See [Wazuh logtest](https://documentation.wazuh.com/4.14/user-manual/reference/tools/wazuh-logtest.html) and [JSON decoder](https://documentation.wazuh.com/4.14/user-manual/ruleset/decoders/json-decoder.html).

## Reproduce

Install the project per the README. Run from the repository root in PowerShell with a local Docker engine in WSL. Replace kali-linux with your distribution name. Docker needs network access only for the initial pull. Use a new destination on every run.

~~~powershell
$bg = "../../work/venv/Scripts/brahmaguard.exe"
$distro = "kali-linux"
wsl.exe -d $distro --exec docker pull wazuh/wazuh-manager@sha256:f7886406c49da4aa4fe3636f3e9e2d564c8b97c45e72c28d6c73f011114a2290
& $bg export-wazuh --wsl $distro --profile basic --fixtures examples/heartbeat.txt --out runs/basic
& $bg export-wazuh --wsl $distro --profile extended --fixtures examples/heartbeat.txt --out runs/extended
& $bg compare --manifest examples/heartbeat-manifest.json --fixtures examples/heartbeat.txt --contract examples/wazuh-contract.json --baseline runs/basic --candidate runs/extended --out runs/assessment
& $bg export-wazuh --wsl $distro --profile json --fixtures examples/fixtures.jsonl --out runs/json
~~~

For a fresh Windows virtual environment set $bg to .venv/Scripts/brahmaguard.exe. When Docker runs directly on the same OS, omit --wsl and call docker pull directly. The native Linux path has not been independently tested.

Open runs/assessment/index.html or inspect report.json. To replay without Docker, substitute examples/wazuh/basic and examples/wazuh/extended as the snapshot folders. The JSON profile uses examples/manifest.json and examples/fixtures.jsonl. Never pair it with a text profile. If export returns 3, check Docker availability, image digest, destination and LF fixture endings. No complete snapshot is published on failure.

## Evidence and limits

| Profile | Input and mapping | Verified observations |
|---|---|---|
| basic | Four BGHEART lines. A lab decoder maps bg_id, service_name, duration_ms and ready. | Four matched IDs. Required fields present. |
| extended | Same bytes with an additional optional region capture. | Four additions and PASS. Reversing the snapshots yields four lost optional fields and REVIEW. Both sides remain fully compliant. |
| json | Four JSON heartbeats through the stock JSON decoder. Nested service.name becomes a literal canonical key. | Wazuh reports duration_ms and ready as strings, including "0" and "false". The exporter retains those strings. |

The dedicated Wazuh contract checks the observed string representation. It does not check the semantic validity of numeric or boolean text. The original typed contract is unchanged. Replaying the JSON capture against itself with the original contract produces eight persistent type violations and REVIEW. This is a contract mismatch, not a new regression.

Each capture verifies the returned event against the input inside the container and the decoder and fixture identity in the exporter. A missing identity, unexpected decoder or incomplete response blocks export. Only allowlisted normalized fields are written. Snapshots contain synthetic values. Raw events, session data and container identifiers are omitted. Existing destinations are refused.

## Automated verification

Default pytest runs use committed snapshots and mocked failure paths. For live verification run the following in a dedicated PowerShell session after pulling the pinned image.

~~~powershell
$env:BG_LIVE = "1"
$env:BG_WSL = "kali-linux"
../../work/venv/Scripts/python.exe -m pytest -q
~~~

Pull both images from the [upgrade guide](upgrade.md) before running the full suite. Six live tests rerun the profiles on both builds and compare metadata and result files byte for byte with the committed examples. The export command returns zero on successful capture. Compatibility verdicts come from compare.
