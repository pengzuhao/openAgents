---
name: agi-run
description: 仅用于跨夜/长程无人值守工程：睡前一次授权预检、跨套件委托、.agi/STATE.json 断点续跑、客观验证与 2 轮熔断。日常开发、局部修改与简单任务勿自动触发。
---

# `/agi-run` — 跨夜/长程无人值守护栏

> **适用边界**：日常开发直接用原生 Gemini + `/swarm`，不要套本流程增加仪式感。仅在跨夜无人值守、需要断点续跑或防死循环熔断时启用。

## 4 步轻闭环

### 1. 睡前一次授权（`PHASE_0_PREFLIGHT`）
初始化台账并按 [`references/routing-and-preflight.md`](references/routing-and-preflight.md) 一次性核查权限、凭据存在性、配额与工具，经用户确认后再开工：
```bash
python3 scripts/state_ledger.py init --project "<slug>" --mode "<greenfield|retrofit>"
python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved
```

### 2. 委托定型与并行施工（无需逐小步改阶段）
- 产品定型/旧仓体检（含面向用户产品锁核心闭环 + 2–3 个亮点防毛坯房）委托 `open-pm`；影视委托 `open-movie`；音乐委托 `open-music`。
- 将工程拆成文件互斥切片，派 `agi-builder` 在隔离工作区并行施工并合入目标分支。

### 3. 全部合入后再启验证（禁止提前空等）
- **仅在并行切片全部合入后**启动低延迟 `agi-verifier`（只读），执行构建、单测与 **1 正 + 1 负 E2E**。
- 涉及产品/UX 验收时，委托 `open-pm`（`/pm-review`）盲测。

### 4. 账本收口与 2 轮熔断
按 [`references/convergence-protocol.md`](references/convergence-protocol.md) 记录轮次并检查熔断：
```bash
python3 scripts/state_ledger.py record-round --round <N> --verdict <PASS|FAIL> ...
python3 scripts/state_ledger.py check-breaker
```
- 第 2 轮起自动开启 `Scope Lock`；`check-breaker` 退出码 `2` 时**立刻停机上报**，绝不盲跑第 3 轮。
- 全部通过且 `check-breaker` 退出 `0` 后，转入 [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md) 收尾。
