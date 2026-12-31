# 收敛协议、`Finding Ledger` 与熔断器

`open-agi` 强制执行有界收敛，确保自主运行要么达到客观验证通过，要么携带可操作证据干净停机。

## 状态文件

默认路径：`.agi/STATE.json`（仅通过 `scripts/state_ledger.py` 以原子写入并替换方式维护）。

合法阶段：
- `PHASE_0_PREFLIGHT` — 盘点权限、凭证、配额与工具
- `PHASE_1_DISCOVERY` — 委派专业立项/审计与工程切片规划
- `PHASE_2_BUILD` — 并行隔离 `agi-builder` 构建与集成
- `PHASE_3_VERIFY` — 只读独立 `agi-verifier` 客观验证
- `PHASE_4_REVIEW` — 委派专业评审与轮次收敛核算
- `PHASE_5_SHIP` — 准备进入 `/agi-ship` 卫生审计与本地打包
- `HALTED` — 熔断器已触发，等待用户明确决策
- `COMPLETED` — 已完成本地打包与校验

## `Finding Ledger` 语义

每条发现项包含唯一 ID（如 `F-001`、`PM-002`）、严重级别、来源（`agi-verifier` 或委派套件）、状态与 `consecutiveFailures` 计数器。

### 严重级别
- **`P0`** — 构建/语法失败、崩溃、丢数据、核心路径损坏或阻断发布的未验证声明。
- **`P1`** — 契约破坏、负向/边界路径失败或专业评审中的阻塞缺陷。
- **`P2`** — 非阻塞打磨项、轻微技术债或可延后改进项。

### 状态取值
- **`OPEN`** — 新登记或验证失败；若为 `P0`/`P1` 则必须处理。
- **`ACCEPT`** — 已确认有效，纳入当前/下一轮定向修复范围。
- **`DEFER-P2`** — 显式延后的非阻塞 `P2` 项（`state_ledger.py` 会拒绝将 `P0`/`P1` 设为 `DEFER-P2`）。
- **`VERIFIED`** — 经独立验证确认修复，`consecutiveFailures` 清零。

## `Scope Lock`（第 2 轮起）

当第 1 轮记录为 `FAIL`（或记录任意 `round >= 2`）时，`state_ledger.py` 自动置位 `scopeLock: true`。

**`Scope Lock`** 生效期间：
- `agi-builder` **仅**修复台账内已追踪的 `OPEN` / `ACCEPT` 阻塞发现项及由修复直接引入的回归。
- 禁止臆想重构、顺手加需求或无关样式改动。
- `agi-verifier` 复验全部未决发现项 ID，并重跑核心回归测试。

## 硬性 2 轮熔断器

- 每次执行 `record-round` 时，每个列入 `--failed` 的发现项都会将 `consecutiveFailures` 加 `1` 并置回 `OPEN`；脚本拒绝重复记录相同轮次编号（退出码 `1`）。
- 每个列入 `--verified` 的发现项都会将 `status` 置为 `VERIFIED` 并将 `consecutiveFailures` 清零。
- **触发条件**：若**任意** `severity` 为 `P0`/`P1` 且 `status != "VERIFIED"` 的发现项达到 `consecutiveFailures >= 2`：
  - `breaker.tripped` 置为 `true`
  - `breaker.haltedFromPhase` 记录触发前所在阶段
  - `phase` 切换为 `HALTED`
  - `check-breaker` 返回退出码 **`2`**（未触发返回 `0`）

### 熔断触发后的处理闭环
1. 立即停机——**严禁**自动发起第 3 轮修复。
2. 执行 `state_ledger.py status`，收集两轮失败的准确报错输出。
3. 向用户提供 2–3 个具体选项并等待审批：
   - 调整/收窄技术方案或设计
   - 转交对应专业套件重新评估（`open-pm`、`open-movie`、`open-music`）
   - 保留现场转人工排查
4. 仅在用户批准修订方案后，执行 `reset-breaker` 解锁（保留 `Scope Lock`、将未验证 `P0`/`P1` 的 `consecutiveFailures` 归零、写入 `history` 与 `phaseHistory` 审计记录，默认恢复至 `haltedFromPhase` 或 `PHASE_2_BUILD`）：
   ```bash
   python3 ../agi-run/scripts/state_ledger.py reset-breaker --reason "<已批准的修订方案>"
   ```
   （若从 `skills/agi-run/` 目录执行，路径为 `scripts/state_ledger.py`；可选 `--target-phase <VALID_PHASE>` 指定恢复阶段。）

## CLI 速查

```bash
# 1. 初始化台账
python3 scripts/state_ledger.py init --project my-app --mode greenfield

# 2. Phase 0 用户批准后推进阶段（跳过预检直接进入 PHASE_2..5 会在 stderr 打印 warning）
python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved

# 3. 登记发现项
python3 scripts/state_ledger.py add-finding --id F-001 --severity P0 --title "干净构建失败" --source agi-verifier
python3 scripts/state_ledger.py add-finding --id F-002 --severity P2 --title "文档措辞微调" --source agi-verifier

# 4. 记录验证轮次（拒绝重复轮次号）
python3 scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --defer-p2 F-002 --summary "缺少导入"

# 5. 检查熔断器（exit 0 = 正常，exit 2 = 已熔断）
python3 scripts/state_ledger.py check-breaker

# 6. 用户批准修订方案后解锁熔断（保持 Scope Lock）
python3 scripts/state_ledger.py reset-breaker --reason "已批准替换依赖解析方案"

# 7. 查看精简状态（可加 --json）
python3 scripts/state_ledger.py status
```
