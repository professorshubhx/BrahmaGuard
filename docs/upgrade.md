# Wazuh upgrade assessment | 4.13.1 to 4.14.12

This matrix compares clean, independent manager containers. It does not install an upgrade over a running manager, migrate stored data or verify a production rollout. The scope is normalization of four synthetic heartbeat events per profile. The comparison checks parsing, field presence and primitive types. It does not check the meaning of values or rule performance.

## Run from the repository root

Use the installed BrahmaGuard entry point. The first command replays committed captures without Docker. Live mode creates six disposable containers and preserves the six normalized snapshots under captures/. Each output directory must be new.

~~~powershell
$bg = "../../work/venv/Scripts/brahmaguard.exe"
& $bg upgrade-wazuh --out runs/replay
$distro = "kali-linux"
wsl.exe -d $distro --exec docker pull wazuh/wazuh-manager@sha256:c14555ff9422b55a36c5e13ecedd84146ba1f583ef1bd78f8528acad9541d169
wsl.exe -d $distro --exec docker pull wazuh/wazuh-manager@sha256:f7886406c49da4aa4fe3636f3e9e2d564c8b97c45e72c28d6c73f011114a2290
& $bg upgrade-wazuh --live --wsl $distro --out runs/live
~~~

For a fresh Windows environment use .venv/Scripts/brahmaguard.exe. With native Docker omit --wsl. To export a single profile follow [the lab guide](wazuh.md) and pass --build 4.13.1 or --build 4.14.12 (default). The image digest is pinned and each container checks its logtest version. The runner limits resources, disables external networking and mounts no host directories.

## Reading results

summary.json records the mode, image references, scenario counts and two exit codes. Each scenario folder has index.html and report.json. In replay mode the image references indicate the expected builds, not a new verification of the image. Replay checks metadata, fixture digests and pairing. Live mode runs each profile once per build and reuses those results for the mixed comparisons.

| Scenario | 4.13.1 | 4.14.12 | Observed result |
|---|---|---|---|
| json | json | json | PASS, no findings |
| basic | basic | basic | PASS, no findings |
| extended | extended | extended | PASS, no findings |
| add-region | basic | extended | PASS, four optional additions |
| remove-region | extended | basic | REVIEW, four lost optional fields |

The version_only_exit_code covers the first three scenarios. The command returns the highest exit code across all five, so the expected result is 1 for this matrix even when version_only_exit_code is 0. The deliberate configuration change accounts for all four review items. The string contract reflects the observed Wazuh output. The original typed contract remains unchanged.

A new required-field regression yields 2. A failed capture, unsupported pairing or invalid provenance yields 3 and no new report directory. Use --examples to select a copy of the entire examples tree. Live pytest verification requires both pinned images and the environment variables described in the lab guide.
