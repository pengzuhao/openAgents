# 跨套件路由与睡前一次预检清单

## 跨套件路由表（只委托不复制）

| 任务域 | 委托套件 | 入口 | `open-agi` 仅保留 |
| --- | --- | --- | --- |
| 新产品立项/重构审计（锁定核心闭环 + 2–3 个高杠杆亮点防毛坯房） | `open-pm` | `/pm-kickoff`, `/pm-refactor` | 预授权、切片拆分与 `.agi/STATE.json` |
| 盲测 UX / 产品契约验收 | `open-pm` | `/pm-review`, `pm-critic` | 登记返回 ID、严重度与熔断判定 |
| 影视剧本 / GPU 拍摄 / 后期验片 | `open-movie` | `/movie-script`, `/movie-shoot`, `/movie-post` | 预检配额、续跑账本 |
| 音乐作词 / 开源模型盲测 / FLAC 母带 | `open-music` | `/music-compose`, `/music-produce`, `/music-master` | 预检配额、续跑账本 |
| 纯工程切片实现与客观验证 | `open-agi` | `agi-builder`, `agi-verifier`, `/agi-ship` | 全流程护栏 |

## Phase 0 睡前一次预检（4 项）

1. **权限边界**：确认目标仓库可写范围、是否允许 git worktree 隔离、禁用操作（禁强推/公开发布/破坏性删除）。
2. **凭据存在性**：仅核验登录态/Token 是否存在且有效，**绝不打印或写入密钥值**。
3. **配额与成本**：估算轮次（默认 2 轮熔断上限）、云端/生成 API 配额与降级止损方式。
4. **工具与依赖**：核验本地 CLI（`python3`/`git`/`node`/`agy` 等）、锁文件与测试环境是否齐全。

用 `ask_question` 一次性汇报并获批准后，记录 `python3 scripts/state_ledger.py set-phase --phase PHASE_1_DISCOVERY --preflight-approved`。
