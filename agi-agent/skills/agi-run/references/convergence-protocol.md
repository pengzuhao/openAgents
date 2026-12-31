# Convergence Protocol, Finding Ledger & Circuit Breaker

`open-agi` enforces bounded convergence so autonomous runs either reach objectively verified completion or halt cleanly with actionable evidence.

## State File

Default path: `.agi/STATE.json` (managed exclusively via `scripts/state_ledger.py` using atomic write-and-replace).

Valid phases:
- `PHASE_0_PREFLIGHT` — inventorying permissions, credentials, quotas, and tools
- `PHASE_1_DISCOVERY` — delegated specialist kickoff/audit and engineering slice plan
- `PHASE_2_BUILD` — parallel isolated `agi-builder` execution and integration
- `PHASE_3_VERIFY` — independent read-only `agi-verifier` execution
- `PHASE_4_REVIEW` — delegated specialist review and round convergence accounting
- `PHASE_5_SHIP` — ready for `/agi-ship` hygiene audit and local packaging
- `HALTED` — circuit breaker tripped; requires explicit human decision
- `COMPLETED` — shipped locally and verified

## Finding Ledger Semantics

Every finding has a unique ID (e.g. `F-001`, `PM-002`), severity, source (`agi-verifier` or delegated suite), status, and `consecutiveFailures` counter.

### Severities
- **`P0`** — Build/syntax failure, crash, data loss, broken core path, or unverified claim blocking release.
- **`P1`** — Broken contract, failing negative/boundary path, or blocking specialist review defect.
- **`P2`** — Non-blocking polish, minor tech debt, or deferred improvement.

### Statuses
- **`OPEN`** — Newly recorded or failed verification; requires attention if `P0`/`P1`.
- **`ACCEPT`** — Acknowledged as valid and scheduled for targeted remediation in the current/next round.
- **`DEFER-P2`** — Explicitly deferred non-blocking `P2` item (rejected by `state_ledger.py` for `P0`/`P1`).
- **`VERIFIED`** — Independently confirmed fixed; resets `consecutiveFailures` to `0`.

## Scope Lock (Round 2+)

When Round 1 records `FAIL` (or any Round `>= 2` is recorded), `state_ledger.py` automatically sets `scopeLock: true`.

While **Scope Lock** is active:
- Builders fix **only** tracked `OPEN` / `ACCEPT` blocking findings and regressions directly caused by those fixes.
- No speculative refactors, new features, or cosmetic churn.
- `agi-verifier` re-verifies all open finding IDs plus the core regression suite.

## Hard 2-Round Circuit Breaker

- On each `record-round`, every finding listed in `--failed` increments `consecutiveFailures` by `1` and returns to `OPEN`.
- Every finding listed in `--verified` sets `status` to `VERIFIED` and resets `consecutiveFailures` to `0`.
- **Trip Condition**: If **any** finding with `severity` in `{P0, P1}` and `status != "VERIFIED"` reaches `consecutiveFailures >= 2`:
  - `breaker.tripped` is set to `true`
  - `breaker.haltedFromPhase` captures the active phase
  - `phase` transitions to `HALTED`
  - `check-breaker` exits with code **`2`** (clear state exits `0`)

### What to Do When the Breaker Trips
1. Stop immediately—do **not** launch Round 3 automatically.
2. Inspect `state_ledger.py status` and gather the exact error outputs from both failed rounds.
3. Escalate to the user with 2–3 concrete options:
   - Narrow/change the technical approach or design
   - Re-route to the relevant specialist suite (`open-pm`, `open-movie`, `open-music`)
   - Accept manual user intervention, then mark the finding resolved via `/agi-resume`

## CLI Quick Reference

```bash
# 1. Initialize run
python3 scripts/state_ledger.py init --project my-app --mode greenfield

# 2. Advance phase after Phase 0 user sign-off
python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved

# 3. Record findings
python3 scripts/state_ledger.py add-finding --id F-001 --severity P0 --title "Clean build fails" --source agi-verifier
python3 scripts/state_ledger.py add-finding --id F-002 --severity P2 --title "Minor doc phrasing" --source agi-verifier

# 4. Record verification round
python3 scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --defer-p2 F-002 --summary "Missing import"

# 5. Check circuit breaker (exit 0 = clear, exit 2 = tripped)
python3 scripts/state_ledger.py check-breaker

# 6. Inspect concise status (or add --json)
python3 scripts/state_ledger.py status
```
