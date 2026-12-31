# Open AGI (`open-agi`)

`open-agi` v0.1.0 is a lean meta-orchestrator plugin for Antigravity. It coordinates end-to-end autonomous delivery—high-level decomposition, cross-suite routing, Phase 0 preflight authorization, isolated parallel building, state persistence, objective verification, bounded convergence, and local open-source packaging—**without duplicating specialist suites**.

## Separation of Powers

`open-agi` intentionally owns orchestration mechanics only. Domain craft and subjective judgment are delegated to dedicated sibling suites:

| Suite | Owns | Delegated Triggers / Agents |
| --- | --- | --- |
| **`open-agi`** (this plugin) | Goal decomposition, cross-suite routing, Phase 0 preflight authorization, isolated parallel workspaces, `.agi/STATE.json` ledger, objective build/test/E2E verification, 2-round circuit breaker, local ship hygiene | `agi-commander`, `agi-builder`, `agi-verifier`, `/agi-run`, `/agi-resume`, `/agi-ship` |
| **`open-pm`** | Product kickoff, competitor scouting, legacy codebase product audits, prototype sign-off, blind UX & contract reviews | `pm-scout`, `pm-director`, `pm-critic`, `/pm-kickoff`, `/pm-refactor`, `/pm-review` |
| **`open-movie`** | Film scripting, shooting, and post-production workflows | `/movie-script`, `/movie-shoot`, `/movie-post` |
| **`open-music`** | Music composition, production, and mastering workflows | `/music-compose`, `/music-produce`, `/music-master` |

> **Hard Rule:** Do not embed product-management rubrics, competitor scouting prompts, or subjective UX veto lists inside `open-agi`. Route those phases to `open-pm` and record only finding IDs, severities, and convergence states in `.agi/STATE.json`.

## Agent Matrix

| Agent | Role | `mainAgent` | `subagent` | `model` | Tools | Write Access |
| --- | --- | --- | --- | --- | --- | --- |
| [`agi-commander`](agents/agi-commander.md) | Top-level orchestrator: Phase 0 preflight, task decomposition, cross-suite delegation, ledger governance, escalation | `true` | `true` | `pro` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `ask_question`, `invoke_subagent`, `send_message` | Yes (orchestration/state only; never self-grades) |
| [`agi-builder`](agents/agi-builder.md) | Isolated implementation worker operating on disjoint file slices inside a dedicated git worktree or shared workspace | `false` | `true` | `inherit` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `send_message` | Yes (assigned slice only) |
| [`agi-verifier`](agents/agi-verifier.md) | Independent read-only objective verifier: clean builds, unit checks, 1 happy + 1 negative E2E path | `false` | `true` | `flash` | `read_file`, `run_command`, `invoke_subagent`, `send_message` | **No** (no `write_file` or `edit_file`) |

## Skills Pipeline

| Skill | Purpose |
| --- | --- |
| [`/agi-run`](skills/agi-run/SKILL.md) | End-to-end delivery for **greenfield** (0-to-1) and **retrofit** (existing/messy repo) runs: Phase 0 preflight → delegated discovery/audit → parallel isolated build → objective verify → delegated specialist review → convergence & circuit breaker. |
| [`/agi-resume`](skills/agi-resume/SKILL.md) | Rehydrates an interrupted or halted run directly from `.agi/STATE.json`, checks the circuit breaker, enforces Scope Lock on round 2+, and dispatches only remaining work. |
| [`/agi-ship`](skills/agi-ship/SKILL.md) | Final hygiene gate before release: privacy/secret scan, one-command `verify.sh`, clean docs, and local packaging—never force-pushes or auto-publishes without explicit user approval. |

## Key Safety Mechanisms

1. **Phase 0 Overnight Preflight Gate**  
   Before any long-running or unattended run starts, `agi-commander` inventories required permissions, credential checks, cloud/API quotas, external tool binaries, and writable paths, then collects a single upfront authorization from the user so execution does not stall mid-run.
2. **Parallel Isolated Workspaces**  
   Every builder receives a strictly disjoint file-ownership list and runs in an isolated git worktree or shared workspace. `agi-commander` integrates verified slices and never grades its own edits.
3. **Finding Ledger & Hard 2-Round Circuit Breaker**  
   [`skills/agi-run/scripts/state_ledger.py`](skills/agi-run/scripts/state_ledger.py) (Python 3 stdlib only) atomically maintains `.agi/STATE.json` with finding states (`OPEN`, `ACCEPT`, `DEFER-P2`, `VERIFIED`). Round 2+ automatically enables **Scope Lock** (fixing only accepted open items and regressions). If any `P0` or `P1` finding fails verification for **2 consecutive rounds**, `check-breaker` exits with code `2`, transitions phase to `HALTED`, and escalates to the user.

## State Ledger Quick Reference

```bash
python3 skills/agi-run/scripts/state_ledger.py init --project demo --mode greenfield
python3 skills/agi-run/scripts/state_ledger.py set-phase --phase PHASE_2_BUILD --preflight-approved
python3 skills/agi-run/scripts/state_ledger.py add-finding --id F-001 --severity P0 --title "Clean build fails"
python3 skills/agi-run/scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --summary "Missing lockfile"
python3 skills/agi-run/scripts/state_ledger.py check-breaker
python3 skills/agi-run/scripts/state_ledger.py status
```

## License

MIT — Copyright openAgents.
