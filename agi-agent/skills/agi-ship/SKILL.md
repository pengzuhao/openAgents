---
name: agi-ship
description: Final open-source shipping hygiene gate. Audits privacy and secrets, ensures a working one-command verify.sh, verifies documentation and plugin/package manifests, and builds local release artifacts without force-pushing or auto-publishing.
---

# `/agi-ship` — Open-Source Hygiene & Local Packaging Gate

Use `/agi-ship` once implementation and verification pass (`PHASE_5_SHIP`) or when preparing an existing repository for clean open-source release.

## Hard Safety Rules

- **Never** run `git push --force`, delete remote branches, publish to package registries, or create public releases without explicit user approval.
- Do **not** hide failing checks behind `|| true`, skipped tests, or stub scripts.
- Keep temporary packaging or smoke-test outputs inside a temp directory and remove them afterwards.

## Checklist

### 1. Precondition Check
If `.agi/STATE.json` exists, verify that no blocking findings remain and the circuit breaker is clear:
```bash
python3 ../agi-run/scripts/state_ledger.py check-breaker
```
Do not ship if exit code is `2` or any `P0`/`P1` finding is still `OPEN`/`ACCEPT`.

### 2. Privacy, Secrets & Hygiene Scan
Verify the repository contains:
- No hardcoded personal filesystem paths, private repository names, or internal hostnames.
- No committed credentials, `.env` files, tokens, or private keys.
- No leftover scratch files, build caches, or unintended binary blobs.
- Clear `.gitignore` and `LICENSE` (matching manifest license metadata).

### 3. One-Command Verification (`verify.sh`)
Confirm (or create via `agi-builder` + verify via `agi-verifier`) a reproducible repository-root `verify.sh` that runs:
- Build / syntax / schema validation
- Unit / component tests
- Minimum smoke verification (1 happy + 1 negative path when applicable)
Execute it cleanly and confirm exit code `0`.

### 4. Documentation & Manifest Readiness
- `README.md` covers purpose, quickstart, requirements, license, and how to run `verify.sh`.
- All internal markdown links resolve to real files.
- Package / plugin manifests have consistent `name`, `version`, `license`, and entry points.

### 5. Local Packaging & User Handoff
- Build the local distributable archive/package (if applicable to the stack) and verify its contents—do not publish remotely.
- Update the ledger if present:
  ```bash
  python3 ../agi-run/scripts/state_ledger.py set-phase --phase COMPLETED --note "Local ship checks passed"
  ```
- Present a concise Ship Summary containing:
  - Commands run and exit codes
  - Produced local artifact path(s)
  - Deferred `P2` items (if any)
  - Optional next commands for the user to review, commit, push, or publish on their own terms.
