# 收敛协议、`Finding Ledger` 与 2 轮熔断

状态文件默认为 `.agi/STATE.json`，仅通过 `scripts/state_ledger.py` 原子维护。

## 关键语义

- **严重度**：`P0`（构建崩/丢数据/核心断链） · `P1`（契约/边界失败/阻断缺陷） · `P2`（可延后打磨项）。
- **状态**：`OPEN`（待修） · `ACCEPT`（纳入修复） · `DEFER-P2`（仅允许 `P2`） · `VERIFIED`（验证通过，失败计数清零）。
- **`Scope Lock`**：第 1 轮 `FAIL` 或进入 `round >= 2` 自动置位 `scopeLock: true`，后续仅修追踪中的 `OPEN`/`ACCEPT` 项与回归。
- **2 轮硬熔断**：同一 `P0`/`P1` 连续 `2` 轮 `--failed` 即置 `phase: HALTED`、`breaker.tripped: true`，`check-breaker` 返回 exit **`2`**；拒绝重复 `--round`（exit `1`）；跳过预检切入 `PHASE_2..5` 会在 stderr 输出 warning。

## 熔断解锁闭环

触发 exit `2` 立即停机，向用户给出 2–3 个选项（换方案 / 转专业套件 / 留现场人工查）。**仅在用户批准后**解锁（保持 `Scope Lock` 并归零失败计数）：

```bash
python3 ../agi-run/scripts/state_ledger.py reset-breaker --reason "<已批准的修订方案>"
```

## 常用 4 条命令

```bash
python3 scripts/state_ledger.py init --project my-app --mode greenfield
python3 scripts/state_ledger.py add-finding --id F-001 --severity P0 --title "干净构建失败" --source agi-verifier
python3 scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --summary "缺少导入"
python3 scripts/state_ledger.py check-breaker   # 0 正常 / 2 熔断
```
