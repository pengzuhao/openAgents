# Cross-Suite Routing & Phase 0 Preflight Checklist

## Cross-Suite Routing Table

`open-agi` delegates domain craft and subjective judgment cleanly rather than duplicating specialist instructions.

| Goal / Domain | Delegate To | Entry Points | What `open-agi` Retains |
| --- | --- | --- | --- |
| New product scoping, competitor research, prototype sign-off | `open-pm` | `pm-scout`, `pm-director`, `/pm-kickoff` | Phase 0 sign-off, build slicing, `.agi/STATE.json` |
| Existing / messy repository product audit & contract locking | `open-pm` | `pm-director`, `/pm-refactor` | Isolated worktree execution, integration, convergence |
| Blind UX, design, or product contract acceptance review | `open-pm` | `pm-critic`, `/pm-review` | Recording returned finding IDs/severities & breaker check |
| Film scripting, shooting, editing, post-production | `open-movie` | `/movie-script`, `/movie-shoot`, `/movie-post` | Preflight quota/tool checks, state ledger, local packaging |
| Music composition, production, mixing, mastering | `open-music` | `/music-compose`, `/music-produce`, `/music-master` | Preflight quota/tool checks, state ledger, local packaging |
| Pure engineering build, test, integration, hygiene | `open-agi` | `agi-builder`, `agi-verifier`, `/agi-ship` | Full orchestration & objective verification |

## Phase 0 Overnight Preflight Authorization Checklist

Run this inventory **once** before unattended or long-running autonomous execution so the run does not pause mid-night waiting for approvals.

### 1. Permissions & Workspace Boundaries
- [ ] Confirm target repository path and writable output directories.
- [ ] Confirm whether git worktrees / temporary branches are permitted for parallel `agi-builder` isolation.
- [ ] Confirm explicit **no-go actions**: no force-push, no remote release publishing, no destructive deletes outside temp dirs.

### 2. Credentials & Auth Checks (Presence Only)
- [ ] Verify required auth sessions, CLI logins, or API tokens are **present and valid** using non-printing status checks.
- [ ] Never echo, log, commit, or embed secret values in `.agi/STATE.json` or handoff reports.
- [ ] If any credential is missing or expired, list exact remediation step for the user before starting.

### 3. Quotas, Cost & Rate Limits
- [ ] Estimate expected subagent rounds (default cap: 2 verification rounds before breaker escalation).
- [ ] Note any external API, cloud compute, image/video/audio generation, or model quota dependencies.
- [ ] Identify fallback behavior or hard stop budget if a quota runs low.

### 4. Tooling & Runtime Dependencies
- [ ] Check required local binaries and versions (e.g. `python3`, `git`, `node`, `npm`, `go`, `cargo`, `agy`, etc.).
- [ ] Confirm whether package installation requires network access and lockfiles already exist.
- [ ] Confirm whether headless browser or emulator tooling is needed for E2E checks.

### 5. Single Upfront User Sign-Off Template

Present one compact summary via `ask_question`:

```markdown
## Phase 0 Preflight Authorization — <project> (<greenfield|retrofit>)
- **Delegated Suites**: <open-pm / open-movie / open-music / none>
- **Isolation Mode**: <git worktree / shared workspace>
- **Credentials Checked (presence only)**: <list OK / MISSING>
- **Tools & Runtimes**: <list OK / MISSING>
- **Quotas / Side Effects**: <network installs, API calls, temp dirs>
- **Hard Guardrails**: Max 2 rounds before circuit-breaker halt; no push/publish without separate sign-off.
- **Approve unattended execution?** [Approve / Revise / Cancel]
```

Record approval with:

```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved
```
