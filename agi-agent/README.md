# Open AGI (`open-agi`)

`open-agi` v0.1.0 是面向 Antigravity 的精简元编排插件。它负责端到端自主交付的核心编排能力——目标拆解、跨套件路由、Phase 0 预检授权、并行隔离构建、状态持久化、客观验证、有界收敛以及本地开源打包——**绝不复制专业子套件的领域规则**。

## 职责分离

`open-agi` 仅负责编排机制；领域工艺与主观评审一律委派给对应的兄弟套件：

| 套件 | 职责范围 | 委派入口 / Agent |
| --- | --- | --- |
| **`open-agi`**（本插件） | 目标拆解、跨套件路由、Phase 0 预检授权、并行隔离工作区、`.agi/STATE.json` 台账、客观构建/测试/E2E 验证、2 轮熔断器、本地发布卫生门禁 | `agi-commander`、`agi-builder`、`agi-verifier`、`/agi-run`、`/agi-resume`、`/agi-ship` |
| **`open-pm`** | 产品立项、竞品调研、老旧仓库产品审计、原型签收、盲测 UX 与契约评审 | `pm-scout`、`pm-director`、`pm-critic`、`/pm-kickoff`、`/pm-refactor`、`/pm-review` |
| **`open-movie`** | 影视剧本、拍摄执行与后期制作流程 | `/movie-script`、`/movie-shoot`、`/movie-post` |
| **`open-music`** | 音乐编创、制作与母带处理流程 | `/music-compose`、`/music-produce`、`/music-master` |

> **硬性原则**：严禁在 `open-agi` 内嵌产品管理评审表、竞品调研提示词或主观 UX 否决清单。相关阶段统一路由至 `open-pm`，`.agi/STATE.json` 仅记录发现项 ID、严重级别与收敛状态。

## Agent 矩阵

| Agent | 角色定位 | `mainAgent` | `subagent` | `model` | 工具清单 | 写权限 |
| --- | --- | --- | --- | --- | --- | --- |
| [`agi-commander`](agents/agi-commander.md) | 顶层编排器：Phase 0 预检、任务拆解、跨套件委派、台账治理、升级决策 | `true` | `true` | `pro` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `ask_question`, `invoke_subagent`, `send_message` | 是（仅编排与状态文件；绝不自评） |
| [`agi-builder`](agents/agi-builder.md) | 隔离实现工作单元：在独立 git worktree 或共享工作区中仅修改互不重叠的文件切片 | `false` | `true` | `inherit` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `send_message` | 是（仅限分配切片） |
| [`agi-verifier`](agents/agi-verifier.md) | 独立只读客观验证器：干净构建、单元测试、1 条正向 + 1 条负向 E2E 路径 | `false` | `true` | `flash` | `read_file`, `run_command`, `invoke_subagent`, `send_message` | **否**（无 `write_file` / `edit_file`） |

## Skill 流水线

| Skill | 核心用途 |
| --- | --- |
| [`/agi-run`](skills/agi-run/SKILL.md) | 覆盖 **greenfield**（从 0 到 1）与 **retrofit**（存量/老旧仓库）的端到端交付：Phase 0 预检 → 委派发现/审计 → 并行隔离构建 → 客观验证 → 委派专业评审 → 收敛与熔断。 |
| [`/agi-resume`](skills/agi-resume/SKILL.md) | 直接从 `.agi/STATE.json` 恢复中断或熔断任务，校验熔断器状态，在第 2 轮及以后严格执行 `Scope Lock`，仅派发剩余工作。 |
| [`/agi-ship`](skills/agi-ship/SKILL.md) | 发布前最终卫生门禁：隐私/密钥扫描、一键 `verify.sh`、文档完善与本地打包——未经用户明确批准绝不强制推送或自动发布。 |

## 关键安全机制

1. **Phase 0 过夜预检门禁**  
   在启动任何长耗时或无人值守任务前，`agi-commander` 一次性盘点所需权限、凭证存在性、云/API 配额、外部 CLI 工具与可写路径，并向用户收集单次前置授权，避免中途卡停。
2. **并行隔离工作区**  
   每个 `agi-builder` 都获得严格互斥的文件归属清单，在独立的 git worktree 或共享工作区运行。`agi-commander` 仅负责集成切片，绝不自评自身改动；且仅在所有并行构建完成并集成后再启动 `agi-verifier`。
3. **Finding Ledger 与硬性 2 轮熔断器**  
   [`skills/agi-run/scripts/state_ledger.py`](skills/agi-run/scripts/state_ledger.py)（仅依赖 Python 3 标准库）以原子写入维护 `.agi/STATE.json`，跟踪发现项状态（`OPEN`、`ACCEPT`、`DEFER-P2`、`VERIFIED`）。第 2 轮起自动开启 **`Scope Lock`**（仅修复已接受的未决项及回归）。若任意 `P0` 或 `P1` 发现项连续 **2 轮**验证失败，`check-breaker` 返回退出码 `2`，阶段自动切换为 `HALTED` 并升级给用户；获批后可通过 `reset-breaker` 解锁并保留 `Scope Lock`。

## 状态台账速查

```bash
python3 skills/agi-run/scripts/state_ledger.py init --project demo --mode greenfield
python3 skills/agi-run/scripts/state_ledger.py set-phase --phase PHASE_2_BUILD --preflight-approved
python3 skills/agi-run/scripts/state_ledger.py add-finding --id F-001 --severity P0 --title "干净构建失败"
python3 skills/agi-run/scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --summary "缺少锁文件"
python3 skills/agi-run/scripts/state_ledger.py check-breaker
python3 skills/agi-run/scripts/state_ledger.py reset-breaker --reason "已批准调整构建方案"
python3 skills/agi-run/scripts/state_ledger.py status
```

## 许可证

MIT — Copyright openAgents.
