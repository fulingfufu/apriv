"""Command-line interface for APRIV capture and diagnostic verification."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from collections.abc import Sequence

from . import __version__
from .baseline import create_baseline
from .models import AprivError
from .verify import verify_workspace


def _default_identity() -> str:
    username = getpass.getuser()
    domain = os.environ.get("USERDOMAIN")
    return f"{domain}\\{username}" if domain else username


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

    verify = commands.add_parser("verify", help="compare a workspace against a saved baseline")
    verify.add_argument("--root", required=True, help="workspace root directory to scan")
    verify.add_argument("--baseline", required=True, metavar="RECORD", help="saved baseline record.json")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "verify":
        try:
            report = verify_workspace(
                root=args.root, record_path=args.baseline, identity=_default_identity(),
                invocation_component="apriv-cli",
            )
        except (AprivError, OSError, ValueError) as exc:
            print(f"apriv verify: error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(report, sort_keys=True, separators=(",", ":")))
        # The implemented verification paths report UNKNOWN, including the V gate.
        return 2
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
