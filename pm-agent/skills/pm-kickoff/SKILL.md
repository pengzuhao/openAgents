---
name: pm-kickoff
description: "新项目 0→1 头部产品把关与立项编排：竞品调研、需求减法、1 页纸契约与多版可交互 HTML 原型拍板。触发词：立项、新项目、0→1、需求梳理、需求减法、写 SPEC、画原型、做个新应用/新工具、pm-kickoff、new product、product kickoff、spec、prototype。"
---

# pm-kickoff — 新项目 0→1 头部把关（v0.8.0）

目标：在写第一行业务代码前，把“做什么、坚决不做什么、凭什么更好用、长什么样”钉死在 1 页纸契约和可交互原型上。通用产品六公理与验收红线以 `../pm-review/references/veto-rubric.md` 为唯一 SSOT。

> 半成品/老仓库改造用 `/pm-refactor`；实现完成后验收用 `/pm-review`。

## 自动匹配领域镜片

根据项目形态加载 **1–2 张** 领域镜片（避免多张叠加稀释重点）：

- 桌面常驻 / 菜单栏 / 系统工具 / 原生客户端 → `references/lenses/desktop-app.md`
- Web 应用 / 仪表盘 / 交互面板 / 浏览器扩展 UI → `references/lenses/web-and-mcp-ui.md`
- 运维排障台 / 监控告警 / 内部效率控制台 → `references/lenses/ops-and-console.md`
- 创作工具 / 内容生成 / 叙事视觉 / 品牌落地页 → `references/lenses/creative-and-content.md`
- 开源 CLI / SDK / 插件 / 开发者工具 → `references/lenses/oss-devtool.md`

通用目录：`references/lenses/*.md`。

## 四步编排流水线

### Step 1：异步标杆侦察（`pm-scout`）

通过 `invoke_subagent` 异步调用 `pm-scout`，传入产品构想、目标用户与匹配镜片路径，获取 2–4 个真实标杆、行业体验底线、目标产物参考基准（非僵化通用数字）、痛点与暗坑清单。等待期间并行整理用户已知约束。

### Step 2：边界拷问与减法定型（`pm-director`）

结合 `pm-scout` 报告与所选镜片，向用户提出 **3–5 个锋利边界问题**（有枚举选项优先用 `ask_question`）：
1. **真实触发时刻与目标用户**：谁在什么高频/痛点时刻打开它？
2. **核心 1–2 个亮点**：只留 1 个功能留哪个？
3. **硬约束**：是否必须免费、免 Key、纯本地离线、免登录、零外部脚本？
4. **明确不做清单（Non-goals）**：首版坚决砍掉哪些伪需求？
5. **不可妥协底线**：一旦破损即不可接受的体验约定是什么？

禁止照单全收吐出大而全清单；主动给出**基于真实目标样本校准的 Opinionated Defaults**（反对机械“一刀切”阈值，见 `../pm-review/references/veto-rubric.md`）。

### Step 3：1 页纸活契约 + 多版可交互 HTML 原型

1. 按 `references/contract-templates.md` 写入项目根目录：
   - `.pm/SPEC.md`：1 页纸立项契约（每条映射可验证行为，零空话）。
   - `.pm/NON_NEGOTIABLES.md`：不可回归的产品约定账本。
2. **UI 项目强制要求**：生成 **2–3 版真正不同** 的可交互 HTML 原型（信息架构、交互机制或视觉气质显著异构，禁止只换配色），写入会话 Artifact 目录 `<appDataDir>/brain/<conversation-id>/<name>.html` 并携带 `ArtifactMetadata: { UserFacing: true, RequestFeedback: false }`。纯 CLI/无 UI 工具可改用真实终端输入/输出对比稿。

### Step 4：硬闸门暂停（HARD GATE PAUSE）

在用户明确批准 `.pm/SPEC.md`、`.pm/NON_NEGOTIABLES.md` 与选定原型前，**严禁编写任何业务实现代码**。明确列出待拍板项（方案选择、默认决策、不做清单）。

拍板通过后：
1. 将最终选择同步回 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md`。
2. 输出紧凑的**开发执行简报**（选定方案、里程碑顺序、镜片红线、真实路径自检命令）。
3. 提醒用户：**实现完成后务必运行 `/pm-review` 盲测验收**。

## 放行前自检

- 已加载 1–2 张匹配镜片（`references/lenses/*.md`）
- 已通过 `pm-scout` 获取真实标杆证据（或明确记录无法联网/无外部标杆）
- 已写入 1 页 `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md`
- UI 项目已在 Artifact 目录生成 2–3 版可交互原型并可预览
- 未在拍板前改写业务源码；拍板后已附开发简报与 `/pm-review` 提醒
