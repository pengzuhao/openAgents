# Open PM（v0.8.0）

有主见、领域无关的通用产品经理 Agent 套件。把**竞品侦察、减法定型、多版原型拍板、半成品手术单**与**零上下文 V1–V8 盲测验收**封装为可复用的 Antigravity 原生插件，杜绝“工程师自嗨毛坯房”、机械一刀切阈值和“改完丢老约定”。

> **在 Antigravity App 中查看**：打开 `Plugins -> Installed -> Open PM`。如需查看或直接选用 `pm-director` 等自定义 Agent，请在布局设置中切换到 **Software Engineering** 布局以显示 Custom Agents 区域。

## 内置角色（Agents）

| Agent | 定位 | 可用模式 | 写权限边界 |
| --- | --- | --- | --- |
| `pm-scout` | 竞品与行业标杆侦察官：只读检索真实参考，产出体验底线、异构样本约束与暗坑清单 | Subagent | 纯只读（无 `write_file` / `edit_file` / `run_command`） |
| `pm-director` | 主产品经理与体验架构师：0→1 需求拷问、实证定标、交互原型拍板与半成品手术单 | Main Agent / Subagent | 仅允许写 `.pm/*.md` 与对话 Artifact 目录 HTML 原型，严禁改业务源码 |
| `pm-critic` | 零上下文毒舌产品验收官：无借口盲测真实界面/命令，按 V1–V8 与契约裁决 | Subagent | 无写权限（不含 `write_file` / `edit_file`，禁止偷改代码） |

## 斜杠命令（Skills）

| 命令 | 场景 | 核心产出与闸门 |
| --- | --- | --- |
| `/pm-kickoff` | 新项目 0→1 立项 | 调 `pm-scout` 调研 -> 追问边界 -> 基于真实样本定标，生成 1 页 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md` -> UI 项目输出 2–3 版可交互 HTML 原型 -> **人工拍板后才允许开工** |
| `/pm-refactor` | 半成品诊断与重构 | 盘点现状与规范主交互面基线、锁死隐性约定 -> 输出 `.pm/REFACTOR_PLAN.md`（必删冗余 / 不可回归约定 / 范式替换方案）-> 同步锁定 `.pm/NON_NEGOTIABLES.md` -> **确认后动手** |
| `/pm-review` | 尾部独立盲测验收 | 预采共享证据包（`skills/pm-review/scripts/collect_evidence.mjs`）-> 三级复验分档（Tier 1 双席并行 / Tier 2 Scope Lock / Tier 3 尾项定向收口），区分发版门禁与只读体检 `V8` 口径，内置反误报历史溯源（`Zero Name-Guessing` / 整改前反证复核闸门），对照 SSOT `veto-rubric.md` 裁决 |

## 六大通用产品公理（SSOT）

完整定义见 [veto-rubric.md](skills/pm-review/references/veto-rubric.md)：

1. **基于对象实证决策，反对机械“一刀切”**（Evidence-Grounded Calibration）
2. **用户自有资产默认可见**（Zero Silent Hiding）
3. **同屏关联区块职责互斥**（Mutual Exclusion）
4. **多端同源与主从单向对齐**（Canonical Surface Alignment）
5. **结构问题用结构解**（Structural Fix over Band-Aid）
6. **硬伤阻断与主观偏好分界**（P0/P1 vs P2 Boundary）

## V1–V8 一票否决红线

放行门槛（PASS）：**0 P0 + 0 P1 + 双席位平均分 >= 7.0**。

| 编号 | 级别 | 封顶 | 含义 |
| --- | --- | --- | --- |
| `V1-ScriptMindset` | P0 | <= 2.5 | 逼用户跑脚本、配环境或弹无谓权限 |
| `V2-BrokenLogic` | P0 | <= 2.5 | 核心断链、假按钮、计数与数据矛盾、删功能留死入口、多端不一致 |
| `V3-BrokenPromise` | P0 | <= 2.5 | 违背 `.pm/NON_NEGOTIABLES.md` 或改丢历史约定 |
| `V8-UnverifiedClaim` | P0 | <= 2.5 | 无真界面/真链路实跑证据就宣称完成，或隐瞒未覆盖载体边界 |
| `V4-ClutterChaos` | P1 | <= 4.5 | 硬伤过载、控件重叠裁切、静默隐藏自有资产或同页重复刷屏 |
| `V5-UserBurden` | P1 | <= 4.5 | 把本该产品默认决定的参数/清理/校准负担甩给用户或套用机械默认值 |
| `V6-BareShell` | P1 | <= 4.5 | 低于同类标杆基础体验底线（如缺持久化、四态恢复或外部依赖回退） |
| `V7-CheapAITaste` | P1 | <= 4.5 | 廉价 AI 模板味、套话废话、紫粉渐变或平庸无记忆点 |

完整判据与反例见 [skills/pm-review/references/veto-rubric.md](skills/pm-review/references/veto-rubric.md)。

## 5 张领域透镜卡（Domain Lenses）

立项、重构与验收时按项目形态自动挂载 1–2 张：

1. `desktop-app.md` — 桌面与跨端客户端（免脚本启停、零无谓权限、单生命周期、跨主题浮窗对比度与瞬态 HUD 生命周期/配置隔离、运行载体边界验证）
2. `web-and-mcp-ui.md` — Web 与交互式 UI（3 秒看懂、多端同源、资产可见与区块互斥、四态与多视口无碰撞）
3. `ops-and-console.md` — 运维与控制台（高噪场景快速排障、降噪不漏报、零单位精度错误）
4. `creative-and-content.md` — 创意与内容产品（反 AI 套话、按作品特性校准节奏与参数、跨段一致性）
5. `oss-devtool.md` — 开源与开发工具（30 秒冷启动、实证默认预设而非参数汤、隐私与本地隔离）

## `.pm/` 动态契约

插件在目标项目根目录维护轻量 1 页级契约文件（建议在 `.gitignore` 中忽略或按团队需要纳入版本管理）：

- `.pm/SPEC.md`：目标用户、第一分钟动线、实证默认决策、**明确不做清单**。
- `.pm/NON_NEGOTIABLES.md`：不可回归的历史产品承诺账本，每次重构与验收必查。
- `.pm/REFACTOR_PLAN.md`：半成品“产品手术单”，明确列出彻底删除项、锁定保留项与重构方案。

## 与 `openAgents` 其他套件的职责边界

`pm-agent`（`open-pm`）**只负责**产品决策、`.pm/*` 动态契约与只读盲测 UX/契约验收：

- **不负责**多套件元编排、并行 worktree 工程执行或跨夜状态账本（由 `agi-agent` / `open-agi` 负责）。
- **不负责**影视分镜拍摄、GPU 管线与后期音频参数（由 `movie-agent` / `open-movie` 负责）。
- **不负责**音乐生成、开源模型盲听选型与无损 FLAC 母带处理（由 `music-agent` / `open-music` 负责）。
