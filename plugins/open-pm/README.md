# Open PM

有主见的产品经理 Agent 套件。把**竞品侦察、减法定型、多版原型拍板、半成品手术单**与**零上下文 V1–V8 盲测验收**封装为可复用的 Antigravity 原生插件，杜绝“工程师自嗨毛坯房”和“改完丢老约定”。

> **在 Antigravity App 中查看**：打开 `Plugins -> Installed -> Open PM`。如需查看或直接选用 `pm-director` 等自定义 Agent，请在布局设置中切换到 **Software Engineering** 布局以显示 Custom Agents 区域。

## 内置角色（Agents）

| Agent | 定位 | 可用模式 | 写权限边界 |
| --- | --- | --- | --- |
| `pm-scout` | 竞品与行业标杆侦察官：只读检索真实付费与开源参考，产出体验底线、痛点与暗坑清单 | Subagent | 纯只读（无 `write_file` / `edit_file` / `run_command`） |
| `pm-director` | 主产品经理与体验架构师：0→1 需求拷问、减法定型、交互原型拍板与半成品手术单 | Main Agent / Subagent | 仅允许写 `.pm/*.md` 与对话 Artifact 目录 HTML 原型，严禁改业务源码 |
| `pm-critic` | 零上下文毒舌产品验收官：无借口盲测真实界面/命令，按 V1–V8 与契约裁决 | Subagent | 无写权限（不含 `write_file` / `edit_file`，禁止偷改代码） |

## 斜杠命令（Skills）

| 命令 | 场景 | 核心产出与闸门 |
| --- | --- | --- |
| `/pm-kickoff` | 新项目 0→1 立项 | 调 `pm-scout` 调研 -> 追问边界 -> 生成 1 页 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md` -> UI 项目输出 2–3 版可交互 HTML 原型 -> **人工拍板后才允许开工** |
| `/pm-refactor` | 半成品诊断与重构（v0.5.0） | 盘点现状与**同仓兄弟界面基线**、逆向提取隐性约定（含视觉/交互资产） -> 输出 `.pm/REFACTOR_PLAN.md`（必删冗余 / 不可回归约定 / 禁止降级的重构方案）-> 同步锁定 `.pm/NON_NEGOTIABLES.md` -> **确认后动手** |
| `/pm-review` | 尾部独立盲测验收（v0.5.0） | Step 0 三视口预采（`1280×800` / `780×800` / `390×844` + 控件碰撞 + 图片/画布真出帧探针，`skills/pm-review/scripts/collect_evidence.mjs`）-> Tier 1 双席并行 / Tier 2 Scope Lock / Tier 3 尾项定向脚本收口；含 `[局部修复]` vs `[范式替换]` 改造分流、反机械压高保护、原生壳分支审计与公网限流回退检查 |

## V1–V8 一票否决红线

放行门槛（PASS）：**0 P0 + 0 P1 + 双席位平均分 >= 7.0**。

| 编号 | 级别 | 封顶 | 含义 |
| --- | --- | --- | --- |
| `V1-ScriptMindset` | P0 | <= 2.5 | 逼用户跑脚本、配环境或弹无谓权限 |
| `V2-BrokenLogic` | P0 | <= 2.5 | 核心断链、假按钮、计数与数据矛盾、删功能留死入口 |
| `V3-BrokenPromise` | P0 | <= 2.5 | 违背 `.pm/NON_NEGOTIABLES.md` 或改丢历史约定 |
| `V8-UnverifiedClaim` | P0 | <= 2.5 | 无真界面或真链路实跑证据就宣称完成 |
| `V4-ClutterChaos` | P1 | <= 4.5 | 信息过载、样式割裂、按钮堆砌、一屏抓不住重点 |
| `V5-UserBurden` | P1 | <= 4.5 | 把本该产品默认决定的参数、清理、分类负担甩给用户 |
| `V6-BareShell` | P1 | <= 4.5 | 低于同类标杆基础体验底线（如缺持久化、空态、错态恢复） |
| `V7-CheapAITaste` | P1 | <= 4.5 | 廉价 AI 模板味、套话废话、紫粉渐变或平庸无记忆点 |

完整判据与反例见 `skills/pm-review/references/veto-rubric.md`。

## 5 张领域透镜卡（Domain Lenses）

立项、重构与验收时按项目形态自动挂载 1–2 张：

1. `desktop-app.md` — 桌面端应用（免脚本启停、零无谓 TCC 弹窗、单生命周期、真包验证）
2. `web-and-mcp-ui.md` — Web 与 MCP UI（3 秒看懂、跨页一致、数据/计数对齐、持久化与批量操作）
3. `ops-and-console.md` — 运维与控制台（凌晨三点 10 秒排障、降噪不漏报、零单位精度错误）
4. `creative-and-content.md` — 创意与内容产品（反 AI 套话、强记忆点节奏、跨章节/跨帧一致性）
5. `oss-devtool.md` — 开源与开发工具（30 秒冷启动、默认预设而非参数汤、隐私与本地覆盖隔离）

## `.pm/` 动态契约

插件在目标项目根目录维护轻量 1 页级契约文件（建议在 `.gitignore` 中忽略或按团队需要纳入版本管理）：

- `.pm/SPEC.md`：目标用户、第一分钟动线、默认决策、**明确不做清单**。
- `.pm/NON_NEGOTIABLES.md`：不可回归的历史产品承诺账本，每次重构与验收必查。
- `.pm/REFACTOR_PLAN.md`：半成品“产品手术单”，明确列出彻底删除项、锁定保留项与重构方案。
