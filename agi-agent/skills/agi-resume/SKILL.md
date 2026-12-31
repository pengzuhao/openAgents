---
name: agi-resume
description: 从 .agi/STATE.json 断点续跑中断、暂停或触发 2 轮熔断的 open-agi 长程任务，不重做已完成阶段，不破坏 Scope Lock。
---

# `/agi-resume` — 断点续跑与熔断解锁

以 `.agi/STATE.json` 为唯一事实来源，按 3 步恢复：

1. **查状态与熔断**
   ```bash
   python3 ../agi-run/scripts/state_ledger.py status
   python3 ../agi-run/scripts/state_ledger.py check-breaker
   ```
   文件不存在则停下并改走 `/agi-run`。

2. **若已熔断（exit `2`）：先拿决策再解锁**
   严禁自动重开修复循环。列出触发熔断的 `P0`/`P1` ID 与两轮报错，等用户批准新方案后执行：
   ```bash
   python3 ../agi-run/scripts/state_ledger.py reset-breaker --reason "<用户批准的修订方案>"
   ```
   （保持 `Scope Lock`，清除连续失败计数。）

3. **接着未完成处跑**
   若 `preflightApproved` 为 `false` 或凭据过期，先补 [`../agi-run/references/routing-and-preflight.md`](../agi-run/references/routing-and-preflight.md) 预检；否则严格遵循 [`../agi-run/references/convergence-protocol.md`](../agi-run/references/convergence-protocol.md) 仅推进剩余切片或未决 `OPEN`/`ACCEPT` 项，收口后转 [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md)。
