---
name: agi-resume
description: 直接从 .agi/STATE.json 恢复中断、暂停或触发 2 轮熔断的 open-agi 任务，不重做已完成阶段，不破坏 Scope Lock。
---

# `/agi-resume` — 基于状态的任务恢复

当会话重启、过夜任务暂停或 2 轮熔断器触发停机时，使用 `/agi-resume`。以 `.agi/STATE.json` 为唯一事实来源——严禁凭零散日志猜测历史进度。

## 恢复步骤

1. **检查台账状态**
   ```bash
   python3 ../agi-run/scripts/state_ledger.py status
   python3 ../agi-run/scripts/state_ledger.py check-breaker
   ```
   若 `.agi/STATE.json` 不存在，立即停止并引导用户改用 `/agi-run`，切勿凭记忆伪造状态。

2. **处理熔断停机（退出码 `2`）**
   - **严禁**自动拉起下一轮自主修复。
   - 展示触发熔断的 `P0`/`P1` 发现项 ID、两轮失败摘要与准确证据。
   - 通过 `ask_question` 向用户确认处理方式：
     1. 批准修订后的技术方案，显式解锁并进入下一轮定向修复。
     2. 将阻塞问题转交归属的专业子套件（`open-pm`、`open-movie` 或 `open-music`）。
     3. 终止本次运行并保留工作区现场供人工排查。
   - 若用户选择**方案 1（批准修订方案）**，立即执行真实解锁命令完成闭环：
     ```bash
     python3 ../agi-run/scripts/state_ledger.py reset-breaker --reason "<用户批准的修订方案>"
     python3 ../agi-run/scripts/state_ledger.py check-breaker
     ```
     （如需指定恢复阶段，追加 `--target-phase <VALID_PHASE>`；未指定时默认回到 `haltedFromPhase` 或 `PHASE_2_BUILD`，且自动保持 `scopeLock: true`。解锁后确认 `check-breaker` 返回退出码 `0` 再继续派发。）

3. **核验 Phase 0 授权**
   - 若 `preflightApproved` 为 `false`，或上次运行后凭证/工具已失效，先按 [`../agi-run/references/routing-and-preflight.md`](../agi-run/references/routing-and-preflight.md) 重新完成 Phase 0 预检再恢复无人值守执行。

4. **从精确记录的阶段继续**
   - `PHASE_0_PREFLIGHT` → 补齐预检清单并获取用户授权。
   - `PHASE_1_DISCOVERY` → 完成委派的专业发现/审计并锁定互斥构建切片。
   - `PHASE_2_BUILD` → 仅针对未完成切片派发 `agi-builder`（`Scope Lock` 生效时仅修复 `OPEN`/`ACCEPT` 发现项）。
   - `PHASE_3_VERIFY` → 待全部构建切片集成后拉起 `agi-verifier`（第 1 轮全量；第 2 轮起 `Scope Lock` + 回归）。
   - `PHASE_4_REVIEW` → 若仍待评审则重新委派专业套件，随后用 `state_ledger.py record-round` 记录本轮结论。
   - `PHASE_5_SHIP` → 直接进入 [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md)。
   - `COMPLETED` → 输出完成摘要；除非用户要求，不再执行额外改动。

5. **第 2 轮起严守 `Scope Lock`**
   - 遵循 [`../agi-run/references/convergence-protocol.md`](../agi-run/references/convergence-protocol.md)：仅触碰台账内 `OPEN`/`ACCEPT` 发现项及其回归，无新失败证据不得重开 `VERIFIED` 项。
