---
name: agi-resume
description: Resume an interrupted, paused, or circuit-breaker-halted open-agi run directly from .agi/STATE.json without redoing completed phases or violating Scope Lock.
---

# `/agi-resume` — State-Driven Run Recovery

Use `/agi-resume` when a session restarts, an overnight run pauses, or the 2-round circuit breaker halts execution. Treat `.agi/STATE.json` as the single source of truth—never guess prior progress from partial logs.

## Recovery Steps

1. **Inspect Ledger State**
   ```bash
   python3 ../agi-run/scripts/state_ledger.py status
   python3 ../agi-run/scripts/state_ledger.py check-breaker
   ```
   If `.agi/STATE.json` does not exist, stop and direct the user to `/agi-run` instead of reconstructing state from memory.

2. **Handle Circuit Breaker Halt (Exit Code `2`)**
   - Do **not** launch another autonomous fix loop automatically.
   - Surface the offending `P0`/`P1` finding IDs, both failed round summaries, and exact evidence.
   - Ask the user via `ask_question` how to proceed:
     1. Approve a revised technical approach and explicitly reset/unblock the next targeted round.
     2. Re-route the blocking issue to the owning specialist suite (`open-pm`, `open-movie`, or `open-music`).
     3. Stop the run and preserve the workspace as-is for manual debugging.

3. **Verify Phase 0 Authorization**
   - If `preflightApproved` is `false` or required credentials/tools expired since the last run, re-run the Phase 0 preflight check from [`../agi-run/references/routing-and-preflight.md`](../agi-run/references/routing-and-preflight.md) before resuming unattended work.

4. **Resume from Exact Recorded Phase**
   - `PHASE_0_PREFLIGHT` → finish preflight checklist and obtain user sign-off.
   - `PHASE_1_DISCOVERY` → complete delegated specialist discovery/audit and finalize disjoint build slices.
   - `PHASE_2_BUILD` → dispatch `agi-builder` only for unfinished slices (or only `OPEN`/`ACCEPT` finding fixes when `Scope Lock` is active).
   - `PHASE_3_VERIFY` → invoke `agi-verifier` (full check on Round 1; Scope Lock + regression on Round 2+).
   - `PHASE_4_REVIEW` → re-invoke delegated specialist review if still pending, then record round outcome via `state_ledger.py record-round`.
   - `PHASE_5_SHIP` → proceed directly to [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md).
   - `COMPLETED` → report completion summary; take no further mutations unless asked.

5. **Enforce Scope Lock on Round 2+**
   - Follow [`../agi-run/references/convergence-protocol.md`](../agi-run/references/convergence-protocol.md): touch only tracked `OPEN`/`ACCEPT` findings and regressions. Do not reopen `VERIFIED` items without new failure evidence.
