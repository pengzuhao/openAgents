#!/usr/bin/env python3
"""Shot manifest state machine and tail retry queue CLI (stdlib only).

Subcommands:
  init          Create a shot manifest from a count or JSON shot list.
  next-batch    Fetch the next batch (main queue first, then tail retry queue).
  mark          Update a shot status and optional media metrics.
  requeue       Push a failed shot onto the tail retry queue (enforces max_retries).
  recover-stale Reset shooting shots left behind by disconnected workers.
  summary       Print status counts, completion stats, and shutdown safety flag.

Exit codes:
  0 - success
  1 - usage / I/O / invalid state error
  2 - summary --strict failed (incomplete shots remain)
  3 - requeue rejected because retry limit was reached
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = ("pending", "shooting", "requeued", "done", "failed", "quarantined")
MARKABLE_STATUSES = ("pending", "shooting", "done", "failed", "quarantined")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_utc(ts: str | None) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Manifest not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("shots"), list):
        raise ValueError("Invalid manifest schema: expected object with 'shots' array.")
    return data


def find_shot(manifest: dict[str, Any], shot_id: str) -> dict[str, Any]:
    for shot in manifest["shots"]:
        if shot.get("id") == shot_id:
            return shot
    raise KeyError(f"Shot not found in manifest: {shot_id}")


def parse_shots_arg(shots_arg: str, default_max_retries: int, now: str) -> list[dict[str, Any]]:
    shots: list[dict[str, Any]] = []
    if shots_arg.isdigit():
        count = int(shots_arg)
        if count <= 0:
            raise ValueError("Shot count must be a positive integer.")
        for idx in range(1, count + 1):
            shots.append(
                {
                    "id": f"S{idx:03d}",
                    "status": "pending",
                    "queue": "main",
                    "retries": 0,
                    "attempts": 0,
                    "max_retries": default_max_retries,
                    "pilot_candidate": False,
                    "output_path": None,
                    "duration_s": None,
                    "rms_dbfs": None,
                    "error": None,
                    "worker": None,
                    "claimed_at": None,
                    "requeued_at": None,
                    "updated_at": now,
                }
            )
        return shots

    shots_path = Path(shots_arg)
    if not shots_path.is_file():
        raise FileNotFoundError(f"--shots must be a positive integer or existing JSON file: {shots_arg}")
    raw = json.loads(shots_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("shots")
        if not isinstance(items, list):
            raise ValueError("JSON shots object must contain a 'shots' array.")
    elif isinstance(raw, list):
        items = raw
    else:
        raise ValueError("JSON shots file must be an array or an object with 'shots'.")

    seen: set[str] = set()
    for idx, item in enumerate(items, start=1):
        if isinstance(item, str):
            shot_id = item.strip()
            pilot = False
            shot_max_retries = default_max_retries
        elif isinstance(item, dict):
            shot_id = str(item.get("id") or item.get("shot_id") or f"S{idx:03d}").strip()
            pilot = bool(item.get("pilot_candidate", False))
            shot_max_retries = int(item.get("max_retries", default_max_retries))
        else:
            raise ValueError(f"Unsupported shot entry at index {idx}.")

        if not shot_id or shot_id in seen:
            raise ValueError(f"Empty or duplicate shot id: {shot_id!r}")
        seen.add(shot_id)
        shots.append(
            {
                "id": shot_id,
                "status": "pending",
                "queue": "main",
                "retries": 0,
                "attempts": 0,
                "max_retries": shot_max_retries,
                "pilot_candidate": pilot,
                "output_path": None,
                "duration_s": None,
                "rms_dbfs": None,
                "error": None,
                "worker": None,
                "claimed_at": None,
                "requeued_at": None,
                "updated_at": now,
            }
        )
    return shots


def cmd_init(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    if manifest_path.exists() and not args.force:
        raise FileExistsError(f"Manifest already exists (use --force to overwrite): {manifest_path}")
    if args.max_retries < 0:
        raise ValueError("--max-retries must be >= 0")

    now = utc_now()
    shots = parse_shots_arg(args.shots, args.max_retries, now)
    manifest: dict[str, Any] = {
        "version": 1,
        "episode": args.episode,
        "max_retries": args.max_retries,
        "created_at": now,
        "updated_at": now,
        "shots": shots,
    }
    atomic_write_json(manifest_path, manifest)
    print(
        json.dumps(
            {
                "ok": True,
                "manifest": str(manifest_path),
                "episode": args.episode,
                "total_shots": len(shots),
                "max_retries": args.max_retries,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_next_batch(args: argparse.Namespace) -> int:
    if args.size <= 0:
        raise ValueError("--size must be positive")
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)

    pool = manifest["shots"]
    if args.pilot_only:
        pool = [s for s in pool if s.get("pilot_candidate")]

    main_pending = [s for s in pool if s.get("status") == "pending"]
    tail_requeued = sorted(
        [s for s in pool if s.get("status") == "requeued"],
        key=lambda s: (s.get("requeued_at") or "", s.get("id") or ""),
    )

    if args.tail_only:
        candidates = tail_requeued
    elif args.no_tail:
        candidates = main_pending
    else:
        candidates = main_pending + tail_requeued

    selected = candidates[: args.size]
    if args.claim and selected:
        now = utc_now()
        worker_id = args.worker or "default"
        for shot in selected:
            shot["status"] = "shooting"
            shot["worker"] = worker_id
            shot["claimed_at"] = now
            shot["attempts"] = int(shot.get("attempts", 0)) + 1
            shot["updated_at"] = now
        manifest["updated_at"] = now
        atomic_write_json(manifest_path, manifest)

    remaining_main = sum(1 for s in pool if s.get("status") == "pending")
    remaining_tail = sum(1 for s in pool if s.get("status") == "requeued")
    print(
        json.dumps(
            {
                "ok": True,
                "claimed": bool(args.claim),
                "count": len(selected),
                "batch": [
                    {
                        "id": s["id"],
                        "queue": s.get("queue", "main"),
                        "retries": s.get("retries", 0),
                        "attempts": s.get("attempts", 0),
                        "worker": s.get("worker"),
                        "claimed_at": s.get("claimed_at"),
                    }
                    for s in selected
                ],
                "remaining_main": remaining_main,
                "remaining_tail": remaining_tail,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    shot = find_shot(manifest, args.id)
    now = utc_now()

    shot["status"] = args.status
    shot["updated_at"] = now
    if args.status != "shooting":
        shot["worker"] = None
        shot["claimed_at"] = None
    if args.status == "done":
        shot["error"] = None
    elif args.error is not None:
        shot["error"] = args.error
    if args.output is not None:
        shot["output_path"] = args.output
    if args.duration_s is not None:
        shot["duration_s"] = args.duration_s
    if args.rms_dbfs is not None:
        shot["rms_dbfs"] = args.rms_dbfs

    manifest["updated_at"] = now
    atomic_write_json(manifest_path, manifest)
    print(json.dumps({"ok": True, "shot": shot}, ensure_ascii=False, indent=2))
    return 0


def cmd_requeue(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    shot = find_shot(manifest, args.id)

    if shot.get("status") in ("done", "quarantined") and not args.force_terminal:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "cannot_requeue_terminal_status",
                    "id": shot["id"],
                    "status": shot.get("status"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    effective_max = (
        args.max_retries
        if args.max_retries is not None
        else int(shot.get("max_retries", manifest.get("max_retries", 1)))
    )
    current_retries = int(shot.get("retries", 0))

    if current_retries >= effective_max:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "retry_limit_exceeded",
                    "id": shot["id"],
                    "retries": current_retries,
                    "max_retries": effective_max,
                    "status": shot.get("status"),
                    "suggestion": "Mark shot as quarantined and escalate instead of retrying infinitely.",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 3

    now = utc_now()
    shot["retries"] = current_retries + 1
    shot["status"] = "requeued"
    shot["queue"] = "tail"
    shot["worker"] = None
    shot["claimed_at"] = None
    shot["requeued_at"] = now
    shot["updated_at"] = now
    if args.error is not None:
        shot["error"] = args.error

    manifest["updated_at"] = now
    atomic_write_json(manifest_path, manifest)
    print(json.dumps({"ok": True, "shot": shot}, ensure_ascii=False, indent=2))
    return 0


def cmd_recover_stale(args: argparse.Namespace) -> int:
    if args.older_than_sec < 0:
        raise ValueError("--older-than-sec must be >= 0")
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    now_dt = datetime.now(timezone.utc).replace(microsecond=0)
    now = now_dt.isoformat().replace("+00:00", "Z")

    recovered_ids: list[str] = []
    for shot in manifest["shots"]:
        if shot.get("status") != "shooting":
            continue
        if args.worker is not None and shot.get("worker") != args.worker:
            continue
        if args.older_than_sec > 0:
            ref_dt = parse_iso_utc(shot.get("claimed_at")) or parse_iso_utc(shot.get("updated_at"))
            if ref_dt is not None and (now_dt - ref_dt).total_seconds() < args.older_than_sec:
                continue

        shot["status"] = "requeued" if shot.get("queue") == "tail" else "pending"
        shot["worker"] = None
        shot["claimed_at"] = None
        shot["updated_at"] = now
        recovered_ids.append(shot["id"])

    if recovered_ids:
        manifest["updated_at"] = now
        atomic_write_json(manifest_path, manifest)

    print(
        json.dumps(
            {
                "ok": True,
                "recovered_count": len(recovered_ids),
                "recovered_ids": recovered_ids,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    shots = manifest["shots"]
    counts = {status: 0 for status in VALID_STATUSES}
    retry_total = 0
    failed_ids: list[str] = []
    quarantined_ids: list[str] = []

    for shot in shots:
        status = str(shot.get("status", "pending"))
        counts[status] = counts.get(status, 0) + 1
        retry_total += int(shot.get("retries", 0))
        if status == "failed":
            failed_ids.append(shot["id"])
        elif status == "quarantined":
            quarantined_ids.append(shot["id"])

    total = len(shots)
    completion_rate = round(counts["done"] / total, 4) if total else 0.0
    gpu_safe_to_shutdown = (
        counts["pending"] == 0 and counts["shooting"] == 0 and counts["requeued"] == 0
    )

    payload = {
        "ok": True,
        "episode": manifest.get("episode"),
        "total": total,
        "max_retries": manifest.get("max_retries", 1),
        "counts": counts,
        "completion_rate": completion_rate,
        "retry_total": retry_total,
        "gpu_safe_to_shutdown": gpu_safe_to_shutdown,
        "failed_ids": failed_ids,
        "quarantined_ids": quarantined_ids,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    if args.strict and counts["done"] != total:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage AI film shot state machine and bounded tail retry queue."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize shot manifest.")
    p_init.add_argument("--manifest", required=True, help="Output manifest JSON path.")
    p_init.add_argument("--shots", required=True, help="Positive integer count or JSON shot list.")
    p_init.add_argument("--episode", default="EP01", help="Episode identifier (default: EP01).")
    p_init.add_argument("--max-retries", type=int, default=1, help="Default max retries per shot (default: 1).")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing manifest.")
    p_init.set_defaults(func=cmd_init)

    p_next = sub.add_parser("next-batch", help="Select next ready batch (main queue then tail).")
    p_next.add_argument("--manifest", required=True, help="Manifest JSON path.")
    p_next.add_argument("--size", type=int, default=4, help="Batch size (default: 4).")
    p_next.add_argument("--claim", action="store_true", help="Atomically mark returned shots as shooting.")
    p_next.add_argument("--worker", default=None, help="Worker ID recorded when --claim is set (default: default).")
    p_next.add_argument("--pilot-only", action="store_true", help="Only consider pilot_candidate shots.")
    group = p_next.add_mutually_exclusive_group()
    group.add_argument("--no-tail", action="store_true", help="Only return main-queue pending shots.")
    group.add_argument("--tail-only", action="store_true", help="Only return tail-queue requeued shots.")
    p_next.set_defaults(func=cmd_next_batch)

    p_mark = sub.add_parser("mark", help="Update a shot status and metadata.")
    p_mark.add_argument("--manifest", required=True, help="Manifest JSON path.")
    p_mark.add_argument("--id", required=True, help="Shot ID.")
    p_mark.add_argument("--status", required=True, choices=MARKABLE_STATUSES, help="New status.")
    p_mark.add_argument("--output", default=None, help="Output media file path.")
    p_mark.add_argument("--error", default=None, help="Error detail message.")
    p_mark.add_argument("--duration-s", type=float, default=None, help="Measured duration in seconds.")
    p_mark.add_argument("--rms-dbfs", type=float, default=None, help="Measured audio RMS in dBFS.")
    p_mark.set_defaults(func=cmd_mark)

    p_req = sub.add_parser("requeue", help="Move a failed shot to tail queue if retries remain.")
    p_req.add_argument("--manifest", required=True, help="Manifest JSON path.")
    p_req.add_argument("--id", required=True, help="Shot ID.")
    p_req.add_argument("--error", default=None, help="Reason for retry.")
    p_req.add_argument("--max-retries", type=int, default=None, help="Override retry limit.")
    p_req.add_argument(
        "--force-terminal",
        action="store_true",
        help="Allow requeueing shots in done or quarantined status.",
    )
    p_req.set_defaults(func=cmd_requeue)

    p_rec = sub.add_parser("recover-stale", help="Reset stale shooting shots back to pending/requeued.")
    p_rec.add_argument("--manifest", required=True, help="Manifest JSON path.")
    p_rec.add_argument("--worker", default=None, help="Only recover shots owned by this worker ID.")
    p_rec.add_argument(
        "--older-than-sec",
        type=int,
        default=0,
        help="Only recover shots claimed/updated at least this many seconds ago (default: 0).",
    )
    p_rec.set_defaults(func=cmd_recover_stale)

    p_sum = sub.add_parser("summary", help="Print manifest status summary.")
    p_sum.add_argument("--manifest", required=True, help="Manifest JSON path.")
    p_sum.add_argument("--strict", action="store_true", help="Exit 2 if any shot is not done.")
    p_sum.set_defaults(func=cmd_summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, FileExistsError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
