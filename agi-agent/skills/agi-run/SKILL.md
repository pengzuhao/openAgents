---
name: agi-run
description: 编排端到端自主构建或改造任务，涵盖 Phase 0 预检授权、向 open-pm/open-movie/open-music 的跨套件路由、并行隔离构建、客观验证、Scope Lock 与 2 轮熔断器。
---

# `/agi-run` — 端到端自主编排

当用户希望将一个目标从立项推进到经验证交付，贯穿规划、并行实现、独立验证与专业评审时，使用 `/agi-run`——同时不复制产品、影视或音乐套件的领域规则。

## 支持的运行模式

| 模式 | 适用场景 | 委派的发现 / 审计步骤 |
| --- | --- | --- |
| `greenfield` | 从 0 到 1 的新项目、工具、应用或插件 | 委派 `open-pm`（`/pm-kickoff`）完成产品立项、范围界定与原型签收 |
| `retrofit` | 存量、老旧或半成品仓库改造 | 委派 `open-pm`（`/pm-refactor`）完成代码库产品审计与契约锁定 |

若交付物本质上是影视或音乐，按 [`references/routing-and-preflight.md`](references/routing-and-preflight.md) 路由至 `open-movie` 或 `open-music`。

## 阶段流水线

### `PHASE_0_PREFLIGHT` — 过夜预检授权门禁
1. 初始化状态台账：
   ```bash
   python3 scripts/state_ledger.py init --project "<slug>" --mode "<greenfield|retrofit>"
   ```
   （在 skill 目录执行，或传入 `scripts/state_ledger.py` 的完整路径。）
2. 按 [`references/routing-and-preflight.md`](references/routing-and-preflight.md) 一次性盘点全部前置要求：
   - 所需权限与可写目录
   - 凭证/登录态存在性检查（严禁打印或复制密钥明文）
   - 云资源、API 或模型配额与限流约束
   - 所需 CLI 二进制与运行时版本
   - 外部副作用（网络请求、包安装、部署等）
3. 通过 `ask_question` 向用户呈现一次精简的 Phase 0 授权摘要。
4. 未获用户批准前，**严禁**启动无人值守执行。批准后执行：
   ```bash
   python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved
   ```

### `PHASE_1_DISCOVERY` — 委派发现与架构拆解
1. 将领域界定委派给对应兄弟套件（**严禁**复制对方提示词或评审表）：
   - 产品立项 / 存量审计 → `open-pm`（`pm-scout`、`pm-director`、`/pm-kickoff`、`/pm-refactor`）
   - 影视 → `open-movie`（`/movie-script`、`/movie-shoot`、`/movie-post`）
   - 音乐 → `open-music`（`/music-compose`、`/music-produce`、`/music-master`）
2. **防毛坯房前置亮点**：对于面向用户的产品或工具，必须在 `PHASE_1_DISCOVERY` 委派 `open-pm` 一次性锁定「核心闭环 + 2–3 个高杠杆亮点功能」，避免交付停留在仅能跑通的简陋毛坯房。具体亮点挖掘方法、竞品参考与评审标准完全由 `open-pm` 负责，`open-agi` 只负责在切入构建前确认该蓝图已锁定。
3. 将已获批方案拆解为工程切片，必须明确：
   - 严格**互斥**的文件/目录归属清单
   - 显式依赖关系与集成顺序
   - 可复核的客观验收命令（构建、单测、正向 + 负向 E2E）

### `PHASE_2_BUILD` — 并行隔离执行
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_2_BUILD
```
1. 在独立的 git worktree 或共享工作区中并行派发 `agi-builder`。
2. 要求每个 worker 仅修改分配切片，并返回标准 Slice Result 报告。
3. 将已完成的切片集成至目标工作副本，禁止在 worker 分支内修改 `.agi/STATE.json`。
4. `agi-commander` 只负责编排与集成，绝不自评自身改动。
5. **禁止提前启动 `agi-verifier` 空等**：必须等所有并行 `agi-builder` 全部结束并完成集成后，再进入 `PHASE_3_VERIFY` 启动低延迟 `agi-verifier`。

### `PHASE_3_VERIFY` — 独立客观验证
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_3_VERIFY
```
1. 拉起只读且独立于 `agi-builder` 与 `pm-critic` 的 `agi-verifier`。
2. 必跑检查：干净构建/校验、单元/组件测试、**1 条正向 E2E 路径 + 1 条负向 E2E 路径**。
3. 通过 `state_ledger.py add-finding` 将新增客观失败写入 `Finding Ledger`（`P0`、`P1` 或 `P2`）。

### `PHASE_4_REVIEW` — 委派专业评审与有界收敛
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_4_REVIEW
```
1. 若项目需要产品、UX 或契约验收，委派 `open-pm`（`pm-critic` / `/pm-review`）执行盲测评审。`.agi/STATE.json` 仅记录发现项 ID、严重级别与客观状态引用——严禁把专业评审表复制进 `open-agi`。
2. 按 [`references/convergence-protocol.md`](references/convergence-protocol.md) 记录本轮结果并检查熔断器：
   ```bash
   python3 scripts/state_ledger.py record-round --round <N> --verdict <PASS|FAIL> ...
   python3 scripts/state_ledger.py check-breaker
   ```
3. **第 2 轮起自动开启 `Scope Lock`**：若第 1 轮返回 `FAIL`，第 2 轮**仅**针对 `OPEN`/`ACCEPT` 阻塞发现项及回归派发修复。
4. **硬性 2 轮熔断器**：若 `check-breaker` 返回退出码 `2`，**立即停机**，台账切入 `HALTED`。向用户升级汇报证据与选项；获批新方案后转入 `/agi-resume` 执行 `reset-breaker` 解锁。
5. 非阻塞 `P2` 发现项可标记为 `DEFER-P2`，不阻塞收敛。

### `PHASE_5_SHIP` — 准备本地交付
当 `agi-verifier` 返回 `PASS`、所需专业评审通过且 `check-breaker` 返回退出码 `0` 后：
```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_5_SHIP
```
移交 [`../agi-ship/SKILL.md`](../agi-ship/SKILL.md) 执行最终卫生检查、`verify.sh` 校验、文档审计与本地打包。
