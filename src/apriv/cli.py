"""Command-line interface for APRIV capture and diagnostic verification."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .baseline import create_baseline
from .models import AprivError
from .report_schema import ReportSchemaError, report_errors
from .verify import verify_workspace


def _default_identity() -> str:
    username = getpass.getuser()
    domain = os.environ.get("USERDOMAIN")
    return f"{domain}\\{username}" if domain else username


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apriv",
        description="Agent Post-Rollback Integrity Verifier",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    capture = commands.add_parser("capture", help="capture and save a workspace baseline")
    capture.add_argument("--root", required=True, help="Windows workspace directory to read")
    capture.add_argument("--store", required=True, help="baseline storage directory outside the workspace")
    capture.add_argument("--root-id", required=True, help="stable identifier for the scanned root")
    capture.add_argument("--recovery-point-id", required=True, help="declared recovery point identifier")
    capture.add_argument("--task-id", help="optional task associated with this baseline")
    capture.add_argument("--provider", default="apriv-cli", help="recorded baseline provider")
    capture.add_argument("--identity", default=_default_identity(), help="recorded capturing identity")
    capture.add_argument("--policy-id", default="apriv-default", help="policy cited by provenance")
    capture.add_argument(
        "--quiescence",
        choices=["QUIESCENT", "BUSY", "UNKNOWN"],
        default="UNKNOWN",
        help="declared capture condition; UNKNOWN is the safe default",
    )
    capture.add_argument("--expect-empty-root", action="store_true", help="explicitly declare an empty workspace")
    capture.add_argument(
        "--case",
        choices=["sensitive", "insensitive-preserving"],
        default="insensitive-preserving",
        help="path case semantics; the default fits typical Windows file systems",
    )
    capture.add_argument("--normalize", choices=["none", "nfc"], default="none")
    capture.add_argument("--ignore", action="append", default=[], metavar="GLOB", help="glob-v1 exclusion; repeatable")
    capture.add_argument("--time-source-identity", default="Windows system clock")

    verify = commands.add_parser(
        "verify",
        help="compare a workspace against a saved baseline",
        description=(
            "Compare a workspace against a saved baseline. Without --policy the built-in "
            "apriv-default policy is used. Exit 0: PASS requires a Policy that waives "
            "independence substantiation (for example examples/policies/local-pass.json); "
            "Exit 2: UNKNOWN report; Exit 3: DRIFT report; Exit 1: operational failure "
            "with empty stdout."
        ),
    )
    verify.add_argument("--root", required=True, help="workspace root directory to scan")
    verify.add_argument("--baseline", required=True, metavar="RECORD", help="saved baseline record.json")
    verify.add_argument(
        "--policy",
        metavar="FILE",
        help=(
            "custom apriv-policy/0.1 or apriv-policy/0.2 JSON file; unreadable or invalid "
            "JSON is an operational error, while JSON violating POLICY.md section 3 yields invalid_policy"
        ),
    )

    validate = commands.add_parser(
        "validate-report",
        help="validate a saved JSON report against apriv-report/0.1",
        description=(
            "Validate a saved JSON verification report against apriv-report/0.1. "
            "Exit 0: valid report; stdout is {\"valid\":true}. "
            "Exit 2: schema violations; stdout is {\"valid\":false,\"errors\":[...]}. "
            "Exit 1: file unreadable or invalid JSON; stdout is empty and the error is on stderr."
        ),
    )
    validate.add_argument("report", metavar="REPORT", help="path to a verification report JSON file")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate-report":
        try:
            raw = Path(args.report).read_bytes()
            report = json.loads(
                raw.decode("utf-8", errors="strict"),
                parse_constant=_reject_json_constant,
            )
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print(f"apriv validate-report: error: {exc}", file=sys.stderr)
            return 1
        try:
            errors = report_errors(report)
        except ReportSchemaError as exc:
            print(f"apriv validate-report: error: invalid report schema definition: {exc}", file=sys.stderr)
            return 1
        if errors:
            print(json.dumps(
                {"valid": False, "errors": errors},
                ensure_ascii=False, sort_keys=True, separators=(",", ":"),
            ))
            return 2
        print(json.dumps({"valid": True}, sort_keys=True, separators=(",", ":")))
        return 0
    if args.command == "verify":
        try:
            report = verify_workspace(
                root=args.root, record_path=args.baseline, identity=_default_identity(),
                invocation_component="apriv-cli", policy_path=args.policy,
            )
        except (AprivError, OSError, ValueError) as exc:
            print(f"apriv verify: error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(report, sort_keys=True, separators=(",", ":")))
        if report["result"] == "PASS":
            return 0
        if report["result"] == "DRIFT":
            return 3
        if report["result"] == "UNKNOWN":
            return 2
        return 1
    try:
        result = create_baseline(
            root=args.root,
            store=args.store,
            root_id=args.root_id,
            recovery_point_id=args.recovery_point_id,
            task_id=args.task_id,
            provider=args.provider,
            identity=args.identity,
            policy_id=args.policy_id,
            quiescence=args.quiescence,
            expect_empty_root=args.expect_empty_root,
            case=args.case,
            normalize=args.normalize,
            ignore=args.ignore,
            time_source_identity=args.time_source_identity,
        )
    except (AprivError, OSError, ValueError) as exc:
        print(f"apriv capture: error: {exc}", file=sys.stderr)
        return 1
    output = {
        "status": "created",
        "apriv_baseline_id": result.record["baseline_id"],
        "trust_status": result.record["trust_status"],
        "coverage_gap_count": len(result.record["coverage_gaps"]),
        "root_hash": result.record["root_hash"],
        "manifest_digest": result.record["manifest_digest"],
        "manifest_path": str(result.manifest_path),
        "record_path": str(result.record_path),
    }
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return 0
