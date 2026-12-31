# 跨套件路由与 Phase 0 预检清单

## 跨套件路由表

`open-agi` 将领域工艺与主观评判清晰委派给专业子套件，绝不重复维护相同规则。

| 目标 / 领域 | 委派目标 | 入口 | `open-agi` 保留职责 |
| --- | --- | --- | --- |
| 新产品范围界定、竞品调研、核心亮点与原型签收 | `open-pm` | `pm-scout`、`pm-director`、`/pm-kickoff` | Phase 0 授权、切片拆解、`.agi/STATE.json` |
| 存量 / 老旧仓库产品审计与契约锁定 | `open-pm` | `pm-director`、`/pm-refactor` | 隔离工作区执行、集成与收敛控制 |
| 盲测 UX、设计或产品契约验收评审 | `open-pm` | `pm-critic`、`/pm-review` | 记录发现项 ID/严重级别与熔断检查 |
| 影视剧本、拍摄执行、剪辑与后期制作 | `open-movie` | `/movie-script`、`/movie-shoot`、`/movie-post` | 预检配额/工具盘点、状态台账、本地打包 |
| 音乐编创、制作、混音与母带处理 | `open-music` | `/music-compose`、`/music-produce`、`/music-master` | 预检配额/工具盘点、状态台账、本地打包 |
| 纯工程构建、测试、集成与卫生检查 | `open-agi` | `agi-builder`、`agi-verifier`、`/agi-ship` | 全流程编排与客观验证 |

> **防毛坯房前置亮点**：在 `PHASE_1_DISCOVERY` 阶段，凡面向用户的产品或工具，均应通过上表委派 `open-pm` 锁定「核心闭环 + 2–3 个高杠杆亮点功能」，防止工程实现完成后仅交付简陋的毛坯房骨架。不要在 `open-agi` 内自行复制产品评估细则或竞品调研提示词。

## Phase 0 过夜预检授权清单

在无人值守或长耗时自主执行开始前**一次性**完成以下盘点，避免任务在深夜反复等待授权。

### 1. 权限与工作区边界
- [ ] 确认目标仓库路径与可写输出目录。
- [ ] 确认是否允许创建 git worktree / 临时分支用于并行 `agi-builder` 隔离。
- [ ] 明确**禁区操作**：禁止强制推送、禁止发布远端 Release、禁止删除临时目录之外的文件。

### 2. 凭证与登录态检查（仅检查存在性）
- [ ] 使用不输出明文的状态命令确认所需认证会话、CLI 登录或 API Token **存在且有效**。
- [ ] 严禁在 `.agi/STATE.json` 或交接报告中打印、记录、提交或内嵌密钥明文。
- [ ] 若发现凭证缺失或过期，在开跑前向用户列出准确补救步骤。

### 3. 配额、成本与限流约束
- [ ] 预估子 Agent 执行轮次（默认上限：触发熔断前最多 2 轮验证）。
- [ ] 标注外部 API、云算力、图/音/视频生成或模型配额依赖。
- [ ] 明确配额告急时的降级策略或硬停机预算。

### 4. 工具与运行时依赖
- [ ] 检查所需本地二进制及版本（如 `python3`、`git`、`node`、`npm`、`go`、`cargo`、`agy` 等）。
- [ ] 确认安装依赖是否需要联网，以及锁文件是否已存在。
- [ ] 确认 E2E 检查是否需要无头浏览器或模拟器。

### 5. 单次前置授权摘要模板

通过 `ask_question` 提交一份精简摘要：

```markdown
## Phase 0 预检授权 — <project> (<greenfield|retrofit>)
- **委派套件**: <open-pm / open-movie / open-music / 无>
- **隔离模式**: <git worktree / 共享工作区>
- **凭证检查（仅存在性）**: <逐项列出 OK / MISSING>
- **工具与运行时**: <逐项列出 OK / MISSING>
- **配额 / 副作用**: <联网安装、API 调用、临时目录>
- **硬性护栏**: 最多 2 轮即触发熔断停机；未经单独批准不推送/不发布。
- **是否批准无人值守执行？** [Approve / Revise / Cancel]
```

用户批准后记录状态：

```bash
python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved
```
