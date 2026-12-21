"""Offline assessment command."""
import argparse
import sys
from pathlib import Path

from .adapters import wazuh
from .compare import compare
from .pairing import InputError, load_inputs
from .reports import build_report, publish


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(3, f"INCOMPLETE | {message}\n")


def main(argv=None):
    parser = Parser(prog="brahmaguard", allow_abbrev=False)
    commands = parser.add_subparsers(required=True, dest="command")
    lab = commands.add_parser("export-wazuh", help="Run isolated heartbeat lab", allow_abbrev=False)
    lab.add_argument("--profile", required=True, choices=wazuh.PROFILES)
    lab.add_argument("--fixtures", required=True, type=Path)
    lab.add_argument("--out", required=True, type=Path)
    lab.add_argument("--wsl", help="Windows only. WSL distribution with Docker")
    cmd = commands.add_parser(
        "compare", help="Compare canonical snapshots", allow_abbrev=False)
    for name, help_text in (
        ("manifest", "Expected fixture IDs (JSON)"),
        ("contract", "Source requirements (JSON)"),
        ("baseline", "Baseline snapshot directory"),
        ("candidate", "Candidate snapshot directory"),
        ("out", "New report directory (must not exist)"),
    ):
        cmd.add_argument("--" + name, type=Path, required=True, help=help_text)
    cmd.add_argument("--fixtures", type=Path, help="Verify fixture bytes against the manifest")
    args = parser.parse_args(argv)
    try:
        if args.command == "export-wazuh":
            wazuh.export(args.profile, args.fixtures, args.out, args.wsl)
            print(f"Exported Wazuh 4.14.12 {args.profile} snapshot to {args.out}")
            return 0
        inputs = load_inputs(args.manifest, args.contract, args.baseline,
                             args.candidate, fixtures=args.fixtures)
        assessment = compare(inputs)
        report = build_report(inputs, assessment)
        publish(report, args.out)
    except InputError as exc:
        print(f"INCOMPLETE | {exc}", file=sys.stderr)
        return 3
    except (OSError, UnicodeError):
        print("INCOMPLETE | Cannot write output. Check destination and encoding.", file=sys.stderr)
        return 3

    m = assessment.overall
    print(f"{assessment.verdict} | {m.affected_fixtures}/{m.baseline.expected} fixtures affected"
          f" | open issues {m.issues} | compliance {m.compliant_delta_pp:+.2f} pp")
    print(f"Reports in {args.out} (index.html, report.json)")
    return assessment.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
