# BrahmaGuard 0.1.0 installation

Use Python 3.11 or newer. The release was tested locally on Windows with Python 3.11. For the quickest complete setup, extract the source ZIP. It includes synthetic examples, schemas, tests and documentation. Run commands from its top-level directory. Install from a trusted source. Dependencies require access to a package index or a compatible local wheel directory.

## Windows PowerShell

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install .
    .venv/Scripts/brahmaguard.exe --version

## Linux and macOS

    python3 -m venv .venv
    .venv/bin/python -m pip install .
    .venv/bin/brahmaguard --version

## Wheel or source distribution

If you downloaded the wheel, replace the dot after pip install with the path to brahmaguard-0.1.0-py3-none-any.whl. The wheel contains the CLI, HTML template and lab runner. Use the accompanying source ZIP for examples. Alternatively extract brahmaguard-0.1.0.tar.gz and follow the source instructions. Keep the examples directory intact. The lab checks exact file digests, including line endings.

## Smoke test

The examples below assume Windows. On Unix use .venv/bin/brahmaguard. Run from the extracted source directory.

    .venv/Scripts/brahmaguard.exe compare --manifest examples/manifest.json --contract examples/contract.json --baseline examples/baseline --candidate examples/pass --fixtures examples/fixtures.jsonl --out runs/check

Expect PASS (0). Open runs/check/index.html or read runs/check/report.json. Use a new destination each time. The bundled scenarios also exercise REVIEW (1), FAIL (2) and INCOMPLETE (3). Incomplete runs do not publish a new report.

Docker is optional. See [the upgrade workflow](upgrade.md) for live isolated tests. No Wazuh image is included in this distribution.

## Verify downloads

Compare Get-FileHash -Algorithm SHA256 on each artifact with the corresponding entry in SHA256SUMS.txt. On Linux run sha256sum -c SHA256SUMS.txt in the release folder. Checksums detect differences from the supplied artifacts. No signing key is included.
