#!/usr/bin/env python3
"""Atomic CLI ledger for open-agi (.agi/STATE.json) and 2-round circuit breaker.

Standard library only. Exit codes:
  0 - Success / circuit breaker clear
  1 - Validation, usage, or missing state error
  2 - Circuit breaker tripped (same P0/P1 finding unverified 2 consecutive rounds)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_STATE_PATH = ".agi/STATE.json"

VALID_MODES = ("greenfield", "retrofit")
VALID_PHASES = (
    "PHASE_0_PREFLIGHT",
    "PHASE_1_DISCOVERY",
    "PHASE_2_BUILD",
    "PHASE_3_VERIFY",
    "PHASE_4_REVIEW",
    "PHASE_5_SHIP",
    "HALTED",
    "COMPLETED",
)
VALID_SEVERITIES = ("P0", "P1", "P2")
VALID_STATUSES = ("OPEN", "ACCEPT", "DEFER-P2", "VERIFIED")
BLOCKING_SEVERITIES = ("P0", "P1")
BREAKER_THRESHOLD = 2


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".state.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        print(f"error: state file not found: {path}", file=sys.stderr)
        sys.exit(1)
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {path}: {exc}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(data, dict) or "findings" not in data:
        print(f"error: malformed state file: {path}", file=sys.stderr)
        sys.exit(1)
    return data


def save_state(path: Path, state: dict[str, Any]) -> None:
    state["updatedAt"] = utc_now()
    atomic_write_json(path, state)


def find_finding(state: dict[str, Any], finding_id: str) -> dict[str, Any] | None:
    for item in state.get("findings", []):
        if item.get("id") == finding_id:
            return item
    return None


def evaluate_breaker(state: dict[str, Any]) -> list[dict[str, Any]]:
    offending: list[dict[str, Any]] = []
    for item in state.get("findings", []):
        if (
            item.get("severity") in BLOCKING_SEVERITIES
            and item.get("status") != "VERIFIED"
            and int(item.get("consecutiveFailures", 0)) >= BREAKER_THRESHOLD
        ):
            offending.append(
                {
                    "id": item["id"],
                    "severity": item["severity"],
                    "title": item.get("title", ""),
                    "status": item.get("status", "OPEN"),
                    "consecutiveFailures": int(item.get("consecutiveFailures", 0)),
                }
            )
    return offending


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.state)
    if path.exists() and not args.force:
        print(f"error: state file already exists: {path} (use --force to overwrite)", file=sys.stderr)
        return 1

    now = utc_now()
    state: dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "project": args.project,
        "mode": args.mode,
        "phase": "PHASE_0_PREFLIGHT",
        "round": 0,
        "scopeLock": False,
        "preflightApproved": False,
        "findings": [],
        "rounds": [],
        "breaker": {
            "tripped": False,
            "trippedFindings": [],
            "reason": "",
            "haltedFromPhase": None,
        },
        "phaseHistory": [
            {
                "phase": "PHASE_0_PREFLIGHT",
                "timestamp": now,
                "note": "Initialized state ledger",
            }
        ],
        "createdAt": now,
        "updatedAt": now,
    }
    save_state(path, state)
    print(f"initialized {path} (project={args.project}, mode={args.mode}, phase=PHASE_0_PREFLIGHT)")
    return 0


def cmd_set_phase(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    gated_phases = ("PHASE_2_BUILD", "PHASE_3_VERIFY", "PHASE_4_REVIEW", "PHASE_5_SHIP")
    if (
        args.phase in gated_phases
        and not state.get("preflightApproved", False)
        and not args.preflight_approved
    ):
        print(
            f"warning: transitioning to {args.phase} while preflightApproved is False "
            f"(pass --preflight-approved once Phase 0 authorization is granted)",
            file=sys.stderr,
        )

    state["phase"] = args.phase
    if args.preflight_approved:
        state["preflightApproved"] = True
    if args.scope_lock is not None:
        state["scopeLock"] = args.scope_lock == "true"

    state.setdefault("phaseHistory", []).append(
        {
            "phase": args.phase,
            "timestamp": utc_now(),
            "note": args.note or "",
        }
    )
    save_state(path, state)
    print(
        f"phase={state['phase']} preflightApproved={state['preflightApproved']} "
        f"scopeLock={state['scopeLock']}"
    )
    return 0


def cmd_add_finding(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    if find_finding(state, args.id) is not None:
        print(f"error: finding id already exists: {args.id}", file=sys.stderr)
        return 1

    if args.status == "DEFER-P2" and args.severity in BLOCKING_SEVERITIES:
        print(
            f"error: cannot set DEFER-P2 on blocking severity {args.severity} ({args.id})",
            file=sys.stderr,
        )
        return 1

    now = utc_now()
    finding: dict[str, Any] = {
        "id": args.id,
        "severity": args.severity,
        "title": args.title,
        "source": args.source,
        "status": args.status,
        "consecutiveFailures": 0,
        "lastRound": None,
        "lastEvidence": args.evidence or "",
        "history": [
            {
                "timestamp": now,
                "action": "added",
                "status": args.status,
                "round": state.get("round", 0),
                "note": args.evidence or args.title,
            }
        ],
    }
    state.setdefault("findings", []).append(finding)
    save_state(path, state)
    print(f"added {args.id} ({args.severity}, status={args.status})")
    return 0


def cmd_record_round(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    if args.round < 1:
        print("error: --round must be >= 1", file=sys.stderr)
        return 1

    existing_rounds = [r.get("round") for r in state.get("rounds", [])]
    if args.round in existing_rounds:
        print(f"error: round {args.round} already recorded in ledger", file=sys.stderr)
        return 1

    verified_ids = list(dict.fromkeys(args.verified or []))
    failed_ids = list(dict.fromkeys(args.failed or []))
    accept_ids = list(dict.fromkeys(args.accept or []))
    defer_ids = list(dict.fromkeys(args.defer_p2 or []))

    overlap = set(verified_ids) & set(failed_ids)
    if overlap:
        print(
            f"error: finding(s) cannot be both verified and failed in round {args.round}: "
            f"{sorted(overlap)}",
            file=sys.stderr,
        )
        return 1

    all_ids = list(dict.fromkeys(verified_ids + failed_ids + accept_ids + defer_ids))
    missing = [fid for fid in all_ids if find_finding(state, fid) is None]
    if missing:
        print(f"error: unknown finding id(s): {missing}", file=sys.stderr)
        return 1

    for fid in defer_ids:
        item = find_finding(state, fid)
        assert item is not None
        if item.get("severity") in BLOCKING_SEVERITIES:
            print(
                f"error: cannot DEFER-P2 blocking finding {fid} ({item.get('severity')})",
                file=sys.stderr,
            )
            return 1

    now = utc_now()
    round_scope_locked = bool(state.get("scopeLock", False) or args.round >= 2)

    for fid in accept_ids:
        item = find_finding(state, fid)
        assert item is not None
        item["status"] = "ACCEPT"
        item["lastRound"] = args.round
        item.setdefault("history", []).append(
            {
                "timestamp": now,
                "action": "accept",
                "status": "ACCEPT",
                "round": args.round,
                "note": args.summary or "",
            }
        )

    for fid in defer_ids:
        item = find_finding(state, fid)
        assert item is not None
        item["status"] = "DEFER-P2"
        item["lastRound"] = args.round
        item.setdefault("history", []).append(
            {
                "timestamp": now,
                "action": "defer-p2",
                "status": "DEFER-P2",
                "round": args.round,
                "note": args.summary or "",
            }
        )

    for fid in verified_ids:
        item = find_finding(state, fid)
        assert item is not None
        item["status"] = "VERIFIED"
        item["consecutiveFailures"] = 0
        item["lastRound"] = args.round
        item.setdefault("history", []).append(
            {
                "timestamp": now,
                "action": "verified",
                "status": "VERIFIED",
                "round": args.round,
                "note": args.summary or "",
            }
        )

    for fid in failed_ids:
        item = find_finding(state, fid)
        assert item is not None
        item["status"] = "OPEN"
        item["consecutiveFailures"] = int(item.get("consecutiveFailures", 0)) + 1
        item["lastRound"] = args.round
        item.setdefault("history", []).append(
            {
                "timestamp": now,
                "action": "failed",
                "status": "OPEN",
                "round": args.round,
                "consecutiveFailures": item["consecutiveFailures"],
                "note": args.summary or "",
            }
        )

    state["round"] = max(int(state.get("round", 0)), args.round)
    if args.round >= 2 or args.verdict == "FAIL":
        state["scopeLock"] = True

    state.setdefault("rounds", []).append(
        {
            "round": args.round,
            "timestamp": now,
            "verdict": args.verdict,
            "scopeLocked": round_scope_locked,
            "verifiedIds": verified_ids,
            "failedIds": failed_ids,
            "acceptIds": accept_ids,
            "deferP2Ids": defer_ids,
            "summary": args.summary or "",
        }
    )

    offending = evaluate_breaker(state)
    breaker = state.setdefault(
        "breaker",
        {"tripped": False, "trippedFindings": [], "reason": "", "haltedFromPhase": None},
    )
    if offending:
        ids_label = ", ".join(f"{o['id']}({o['severity']}x{o['consecutiveFailures']})" for o in offending)
        if not breaker.get("tripped"):
            breaker["haltedFromPhase"] = state.get("phase")
        breaker["tripped"] = True
        breaker["trippedFindings"] = offending
        breaker["reason"] = (
            f"Circuit breaker tripped: P0/P1 finding(s) failed {BREAKER_THRESHOLD}+ consecutive rounds: "
            f"{ids_label}"
        )
        state["phase"] = "HALTED"
        state.setdefault("phaseHistory", []).append(
            {"phase": "HALTED", "timestamp": now, "note": breaker["reason"]}
        )
    else:
        breaker["tripped"] = False
        breaker["trippedFindings"] = []
        breaker["reason"] = ""
        breaker["haltedFromPhase"] = None

    save_state(path, state)
    print(
        f"recorded round={args.round} verdict={args.verdict} "
        f"scopeLock={state['scopeLock']} breakerTripped={breaker['tripped']}"
    )
    if breaker["tripped"]:
        print(breaker["reason"], file=sys.stderr)
    return 0


def cmd_check_breaker(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    offending = evaluate_breaker(state)
    tripped = bool(offending or state.get("breaker", {}).get("tripped", False))
    payload = {
        "tripped": tripped,
        "threshold": BREAKER_THRESHOLD,
        "phase": state.get("phase"),
        "round": state.get("round", 0),
        "scopeLock": bool(state.get("scopeLock", False)),
        "offendingFindings": offending,
        "reason": state.get("breaker", {}).get("reason", "")
        if tripped
        else "Circuit breaker clear",
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 2 if tripped else 0


def cmd_reset_breaker(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    reason = (args.reason or "").strip()
    if not reason:
        print("error: --reason must be non-empty", file=sys.stderr)
        return 1

    breaker = state.setdefault(
        "breaker",
        {"tripped": False, "trippedFindings": [], "reason": "", "haltedFromPhase": None},
    )
    offending = evaluate_breaker(state)
    if not breaker.get("tripped", False) and not offending:
        print(
            "error: circuit breaker is not tripped and no P0/P1 findings have "
            f"consecutiveFailures >= {BREAKER_THRESHOLD}",
            file=sys.stderr,
        )
        return 1

    now = utc_now()
    reset_ids: list[str] = []
    for item in state.get("findings", []):
        if (
            item.get("severity") in BLOCKING_SEVERITIES
            and item.get("status") != "VERIFIED"
            and int(item.get("consecutiveFailures", 0)) > 0
        ):
            item["consecutiveFailures"] = 0
            item.setdefault("history", []).append(
                {
                    "timestamp": now,
                    "action": "breaker_reset",
                    "round": state.get("round", 0),
                    "note": reason,
                }
            )
            reset_ids.append(item["id"])

    target_phase = args.target_phase or breaker.get("haltedFromPhase") or "PHASE_2_BUILD"
    breaker["tripped"] = False
    breaker["trippedFindings"] = []
    breaker["reason"] = ""
    breaker["haltedFromPhase"] = None

    state["scopeLock"] = True
    state["phase"] = target_phase
    state.setdefault("phaseHistory", []).append(
        {
            "phase": target_phase,
            "timestamp": now,
            "note": f"Breaker reset: {reason}",
        }
    )

    save_state(path, state)
    reset_label = ", ".join(reset_ids) if reset_ids else "none"
    print(
        f"breaker reset: phase={state['phase']} scopeLock={state['scopeLock']} "
        f"resetFindings={reset_label} reason={reason}"
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = load_state(path)

    if args.json:
        print(json.dumps(state, indent=2, ensure_ascii=False))
        return 0

    breaker = state.get("breaker", {})
    offending = evaluate_breaker(state)
    tripped = bool(offending or breaker.get("tripped", False))

    print(f"Project: {state.get('project')} ({state.get('mode')})")
    print(f"Phase: {state.get('phase')} | Round: {state.get('round', 0)} | Scope Lock: {state.get('scopeLock', False)}")
    print(f"Preflight Approved: {state.get('preflightApproved', False)}")
    print(f"Circuit Breaker: {'TRIPPED' if tripped else 'CLEAR'}")
    if tripped and breaker.get("reason"):
        print(f"  Reason: {breaker['reason']}")

    findings = state.get("findings", [])
    print(f"Findings ({len(findings)}):")
    if not findings:
        print("  (none)")
    for item in findings:
        print(
            f"  - {item['id']} [{item['severity']}] {item['status']} "
            f"(consecutiveFailures={item.get('consecutiveFailures', 0)}): {item.get('title', '')}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    state_parent = argparse.ArgumentParser(add_help=False)
    state_parent.add_argument(
        "--state",
        default=DEFAULT_STATE_PATH,
        help=f"Path to state JSON file (default: {DEFAULT_STATE_PATH})",
    )

    parser = argparse.ArgumentParser(
        prog="state_ledger.py",
        description="Manage open-agi .agi/STATE.json ledger and 2-round circuit breaker.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", parents=[state_parent], help="Initialize a new state ledger")
    p_init.add_argument("--project", required=True, help="Project name or slug")
    p_init.add_argument("--mode", required=True, choices=VALID_MODES, help="Run mode")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing state file")
    p_init.set_defaults(func=cmd_init)

    p_phase = sub.add_parser("set-phase", parents=[state_parent], help="Update run phase")
    p_phase.add_argument("--phase", required=True, choices=VALID_PHASES, help="Target phase")
    p_phase.add_argument(
        "--preflight-approved",
        action="store_true",
        help="Mark Phase 0 preflight authorization approved",
    )
    p_phase.add_argument(
        "--scope-lock",
        choices=("true", "false"),
        default=None,
        help="Explicitly set Scope Lock state",
    )
    p_phase.add_argument("--note", default="", help="Optional transition note")
    p_phase.set_defaults(func=cmd_set_phase)

    p_add = sub.add_parser("add-finding", parents=[state_parent], help="Add a finding to the ledger")
    p_add.add_argument("--id", required=True, help="Unique finding ID (e.g. F-001)")
    p_add.add_argument("--severity", required=True, choices=VALID_SEVERITIES, help="Severity")
    p_add.add_argument("--title", required=True, help="Short objective finding description")
    p_add.add_argument("--source", default="agi-verifier", help="Reporting agent or suite")
    p_add.add_argument("--status", default="OPEN", choices=VALID_STATUSES, help="Initial status")
    p_add.add_argument("--evidence", default="", help="Short command or output evidence")
    p_add.set_defaults(func=cmd_add_finding)

    p_round = sub.add_parser("record-round", parents=[state_parent], help="Record verification round")
    p_round.add_argument("--round", required=True, type=int, help="1-indexed round number")
    p_round.add_argument("--verdict", required=True, choices=("PASS", "FAIL"), help="Round verdict")
    p_round.add_argument("--verified", nargs="*", default=[], help="Finding IDs confirmed VERIFIED")
    p_round.add_argument("--failed", nargs="*", default=[], help="Finding IDs still failing")
    p_round.add_argument("--accept", nargs="*", default=[], help="Finding IDs marked ACCEPT")
    p_round.add_argument("--defer-p2", nargs="*", default=[], help="P2 finding IDs marked DEFER-P2")
    p_round.add_argument("--summary", default="", help="Short round summary")
    p_round.set_defaults(func=cmd_record_round)

    p_breaker = sub.add_parser(
        "check-breaker",
        parents=[state_parent],
        help="Check circuit breaker (exit 0 clear, exit 2 tripped)",
    )
    p_breaker.set_defaults(func=cmd_check_breaker)

    p_reset = sub.add_parser(
        "reset-breaker",
        parents=[state_parent],
        help="Reset a tripped circuit breaker after user approval while keeping Scope Lock",
    )
    p_reset.add_argument(
        "--reason",
        required=True,
        help="Approved revised approach or reset rationale",
    )
    p_reset.add_argument(
        "--target-phase",
        choices=VALID_PHASES,
        default=None,
        help="Phase to resume into (default: haltedFromPhase or PHASE_2_BUILD)",
    )
    p_reset.set_defaults(func=cmd_reset_breaker)

    p_status = sub.add_parser("status", parents=[state_parent], help="Print current ledger status")
    p_status.add_argument("--json", action="store_true", help="Output raw JSON state")
    p_status.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
