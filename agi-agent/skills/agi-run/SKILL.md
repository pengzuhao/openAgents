---
name: agi-run
description: Orchestrate an end-to-end autonomous build or retrofit run with Phase 0 preflight authorization, cross-suite routing to open-pm/open-movie/open-music, isolated parallel builders, objective verification, Scope Lock, and a 2-round circuit breaker.
---

# `/agi-run` — Autonomous End-to-End Orchestration

Use `/agi-run` when the user wants a goal carried from kickoff to verified delivery across planning, parallel implementation, independent verification, and specialist review—without duplicating product, film, or music suite rules.

## Supported Run Modes

| Mode | When to Use | Delegated Discovery / Audit Step |
| --- | --- | --- |
| `greenfield` | 0-to-1 new project, tool, app, or plugin | Delegate product kickoff, scoping, and prototype sign-off to `open-pm` (`/pm-kickoff`) |
| `retrofit` | Existing, messy, or partially finished repository | Delegate codebase product audit and contract locking to `open-pm` (`/pm-refactor`) |

If the deliverable is primarily film or music, route to `open-movie` or `open-music` per [`references/routing-and-preflight.md`](references/routing-and-preflight.md).

## Phase Pipeline

### Phase 0 — Overnight Preflight Authorization Gate
1. Initialize the ledger:
   ```bash
   python3 scripts/state_ledger.py init --project "<slug>" --mode "<greenfield|retrofit>"
   ```
   (Run from the skill directory or pass the full path to `scripts/state_ledger.py`.)
2. Scan and inventory **every** upfront requirement listed in [`references/routing-and-preflight.md`](references/routing-and-preflight.md):
   - Required permissions and writable paths
   - Credential/auth presence checks (never print or copy secret values)
   - Cloud, API, or model quotas and rate limits
   - Required CLI binaries and runtime versions
   - External side effects (network calls, installs, deployments)
3. Present a single concise Phase 0 Authorization Summary via `ask_question`.
4. Do **not** begin unattended execution until the user approves. Once approved:
   ```bash
   python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved
   ```

### Phase 1 — Delegated Discovery & Architecture Decomposition
1. Delegate domain framing to the appropriate sibling suite (do **not** duplicate their prompts or rubrics):
   - Product kickoff / retrofit audit → `open-pm` (`pm-scout`, `pm-director`, `/pm-kickoff`, `/pm-refactor`)
   - Film → `open-movie` (`/movie-script`, `/movie-shoot`, `/movie-post`)
   - Music → `open-music` (`/music-compose`, `/music-produce`, `/music-master`)
2. Decompose the approved plan into engineering slices with:
   - Strictly **disjoint** file/directory ownership lists
   - Explicit dependencies and integration order
   - Concrete objective acceptance commands (build, unit, happy + negative E2E)

### Phase 2 — Parallel Isolated Execution
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_2_BUILD
```
1. Spawn `agi-builder` workers in parallel using isolated git worktrees or shared workspaces.
2. Require each worker to edit only its assigned slice and return the standard Slice Result report.
3. Integrate completed slices into the target working copy without modifying `.agi/STATE.json` inside worker branches.
4. Keep `agi-commander` focused on orchestration and integration—never self-grade edits.

### Phase 3 — Independent Objective Verification
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_3_VERIFY
```
1. Invoke `agi-verifier` (read-only, independent of `agi-builder` and `pm-critic`).
2. Required checks: clean build/validation, unit/component tests, **1 happy E2E path + 1 negative E2E path**.
3. Register new objective failures in the Finding Ledger via `state_ledger.py add-finding` (`P0`, `P1`, or `P2`).

### Phase 4 — Delegated Specialist Review & Bounded Convergence
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_4_REVIEW
```
1. When the project requires product, UX, or contract sign-off, delegate blind review to `open-pm` (`pm-critic` / `/pm-review`). Record only finding IDs, severities, and objective status references in `.agi/STATE.json`—never copy specialist rubrics into `open-agi`.
2. Record the round outcome and evaluate the circuit breaker per [`references/convergence-protocol.md`](references/convergence-protocol.md):
   ```bash
   python3 scripts/state_ledger.py record-round --round <N> --verdict <PASS|FAIL> ...
   python3 scripts/state_ledger.py check-breaker
   ```
3. **Round 2+ Scope Lock**: If Round 1 fails, `Scope Lock` engages automatically. Round 2 dispatches targeted fixes **only** for `OPEN`/`ACCEPT` blocking findings and regressions.
4. **Hard 2-Round Circuit Breaker**: If `check-breaker` exits with code `2`, **stop immediately**. The ledger moves to `HALTED`. Escalate to the user with evidence and concrete decision options.
5. Non-blocking `P2` findings may be recorded as `DEFER-P2` without halting convergence.

### Phase 5 — Ready to Ship
Once `agi-verifier` returns `PASS`, any required specialist review passes, and `check-breaker` exits `0`:
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_5_SHIP
```
Hand off to [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md) for final hygiene verification, `verify.sh`, documentation checks, and local packaging.
