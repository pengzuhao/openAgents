---
name: pm-kickoff
description: "新项目 0→1 头部产品把关与立项编排：竞品调研、需求减法、1 页纸契约与多版可交互 HTML 原型拍板。触发词：立项、新项目、0→1、需求梳理、需求减法、写 SPEC、画原型、做个新应用/新工具、pm-kickoff、new product、product kickoff、spec、prototype。"
---

# pm-kickoff — 新项目 0→1 头部把关

目标：在写第一行业务代码之前，把“做什么、坚决不做什么、凭什么比同类好用、长什么样”钉死在 1 页纸契约和可交互原型上。

> 若项目已是半成品/老仓库且需要清理重构，请改用 `/pm-refactor`；若代码已完成准备验收，请改用 `/pm-review`。

## 自动识别项目形态与加载镜片

根据用户描述或仓库现状，自动识别项目形态，并加载 **1–2 张** 匹配的领域镜片卡片：

- 桌面常驻 / 菜单栏 / 系统工具 / 原生客户端 → `references/lenses/desktop-app.md`
- Web 应用 / 仪表盘 / MCP App / 浏览器扩展 UI → `references/lenses/web-and-mcp-ui.md`
- 运维排障台 / 监控告警 / 内部效率控制台 → `references/lenses/ops-and-console.md`
- 创作工具 / 内容生成 / 叙事视觉 / 品牌落地页 → `references/lenses/creative-and-content.md`
- 开源 CLI / SDK / 插件 / 开发者工具 → `references/lenses/oss-devtool.md`

跨形态项目（例如“带 Web 设置页的开源 CLI”或“偏运维场景的桌面工具”）最多叠加 2 张主镜片，避免规则互相稀释。通用目录：`references/lenses/*.md`。

## 四步编排流水线

### Step 1：异步竞品与体验底线侦察（`pm-scout`）

通过 `invoke_subagent` 异步调用 `pm-scout`，传入：
- 一句话产品构想与目标用户
- 匹配的镜片路径（如 `references/lenses/web-and-mcp-ui.md`）
- 调研目标：找出 2–4 个真实商业或高星开源标杆、行业体验底线清单、常见差评痛点，以及权限/收费墙/持久化暗坑。

并行等待期间，主流程可同时整理用户的已知约束，避免重复提问。

### Step 2：锋利边界拷问与减法定型（`pm-director`）

由 `pm-director` 主导（可当前会话直接推进，或通过 `invoke_subagent` 调度 `pm-director`），结合 `pm-scout` 报告与所选镜片，向用户提出 **3–5 个锋利边界问题**（有明确枚举选项时优先用 `ask_question`）：

1. **真实目标用户与触发时刻**：谁在什么狼狈/高频时刻打开它？
2. **核心 1–2 个不可替代的爽点**：如果只保留 1 个功能，留哪个？
3. **硬约束**：是否必须免费、零 API Key、纯本地离线、免登录、零外部脚本？
4. **明确不做清单（Non-goals）**：第一版坚决砍掉哪些看似酷炫的伪需求？
5. **不可妥协底线**：有哪些一旦破损就完全不可接受的体验约定？

严禁照单全收用户首句话就吐出一份大而全的功能清单；主动提出 **Opinionated Defaults**（默认最优解），减少用户做低价值参数决策的负担。

### Step 3：1 页纸活契约 + 多版可交互 HTML 原型

1. 严格按 `references/contract-templates.md` 写入项目根目录：
   - `.pm/SPEC.md`：1 页纸立项契约（每条都映射到可验证的用户行为，严禁空话）
   - `.pm/NON_NEGOTIABLES.md`：不可回归的产品约定账本
2. **UI 项目强制要求**：只要产品包含界面（桌面 / Web / MCP UI / 控制台 / 创作工具），**必须**生成 **2–3 版真正不同** 的可交互 HTML 原型（信息架构、交互机制或视觉气质显著差异，禁止只换配色微调）。
   - 直接写入当前对话 Artifact 目录：`<appDataDir>/brain/<conversation-id>/<name>.html`
   - 写入时必须携带 `ArtifactMetadata: { UserFacing: true, RequestFeedback: false }`，确保 Antigravity 直接渲染可点击预览，而非把 HTML 源码贴进聊天。
   - 纯 CLI/无 UI 工具可改用“真实终端输入/输出对比稿”替代 HTML 原型。

### Step 4：硬闸门暂停（HARD GATE PAUSE）

在用户明确批准 `.pm/SPEC.md`、`.pm/NON_NEGOTIABLES.md` 以及选定的原型方案之前：
- **严禁开始编写任何业务实现代码。**
- 明确列出需要用户拍板的事项（方案 A/B/C 选择、默认决策是否认可、不做清单是否同意）。

用户拍板通过后：
1. 将最终选择与变更同步回 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md`。
2. 输出一份紧凑的**开发执行简报**（仅含：选定方案、里程碑顺序、必须遵守的镜片红线、真实路径自检命令）。
3. 明确提醒用户：**实现完成后务必运行 `/pm-review` 执行零上下文双席位盲测验收**，禁止仅凭单测绿灯宣告完工。

## 放行前自检清单

- 已加载 1–2 张匹配的 `references/lenses/*.md` 镜片卡片
- 已通过 `pm-scout` 拉取真实标杆证据（或显式记录无法联网/无外部标杆）
- 已写入 1 页纸 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md`，无空洞 PRD 套话
- UI 项目已在对话 Artifact 目录生成 2–3 版可交互 HTML 原型并可正常渲染
- 未在用户拍板前私自修改业务实现源码
- 拍板后已附开发执行简报并提醒收尾运行 `/pm-review`
