---
name: pm-refactor
description: "半成品或老项目产品诊断、去冗余、锁死历史约定与重构手术单编排。触发词：半成品、重构、体检、产品手术单、去毛坯房、清理死入口、防回归、老项目改造、pm-refactor、refactor、audit existing repo、cleanup、dead entry points。"
---

# pm-refactor — 半成品诊断与重构手术

目标：给已经写了一半或越改越乱的项目做一次**克制、精准、不改丢老约定**的产品手术。核心铁律：**先锁死历史约定，再彻底删除冗余死入口，最后重构主交互动线。**

## 四步编排流水线

### Step 1：盘点现状与锁死历史约定

1. 只读盘点：
   - 仓库真实目录结构、真实启动/打包入口（区分“真在用的入口”和“废弃脚本/残留路由”）
   - 用户反馈、吐槽清单与真实运行截图（若存在）
   - 既有 `.pm/NON_NEGOTIABLES.md` 与 `.pm/SPEC.md`（若存在）
2. **缺失账本强制反向提取**：若仓库里尚无 `.pm/NON_NEGOTIABLES.md`，必须从现有代码、README、配置、交互与历史提交中**反向提取隐式产品约定**（例如：免脚本启动、已跑通的导入导出、零 Key 可用、某条快捷键或旧版核心能力），整理清单让用户逐条确认哪些**绝对不能改坏**。
3. 自动匹配并加载 1–2 张领域镜片卡片：`../pm-kickoff/references/lenses/*.md`（desktop-app / web-and-mcp-ui / ops-and-console / creative-and-content / oss-devtool）。

### Step 2：可选标杆对照（`pm-scout`）

当重构涉及“感觉很别扭但说不清哪里落后”或信息架构争议时，通过 `invoke_subagent` 异步调用 `pm-scout` 调研 2–4 个同类成熟标杆，让差距诊断有客观参照，而非凭主观偏好瞎挑刺。

### Step 3：开具产品手术单（`pm-director`）

调用 `pm-director`（引用 `../pm-kickoff/references/lenses/*.md` 与 `../pm-kickoff/references/contract-templates.md`），输出 `.pm/REFACTOR_PLAN.md`，必须清晰拆为三大独立模块：

1. **必须彻底删除的冗余 / 死入口**
   - 列出每一条准备砍掉的重复面板、废按钮、死路由、失效开关、“敬请期待”占位和废弃脚本。
   - 写清关联文件/页面与**删除后防残留核查点**（确保菜单、快捷键、导航栏、文档里同步清干净）。
2. **不可回归的保留约定**
   - 将既有及刚确认的历史约定全部同步更新写入 `.pm/NON_NEGOTIABLES.md`。
   - 任何涉及删除或放宽老约定的调整，必须单独标出请求用户显式签字。
3. **重构后的交互 / 架构方案**
   - 说明新首屏 3 秒动线、合并后的信息架构、补齐的默认决策（Opinionated Defaults）。
   - **UI 项目强制要求**：生成重构前后对比稿或 2–3 版真正不同的可交互 HTML 原型，直接写入对话 Artifact 目录 `<appDataDir>/brain/<conversation-id>/<name>.html`，并附 `ArtifactMetadata: { UserFacing: true, RequestFeedback: false }` 以便直接在 Antigravity 中点击对比拍板。

### Step 4：硬闸门签字（HARD GATE SIGN-OFF）

在用户明确签字批准 `.pm/REFACTOR_PLAN.md`、更新后的 `.pm/NON_NEGOTIABLES.md` 以及目标原型之前：
- **严禁修改任何业务实现源码。**

用户签字后，按固定顺序执行改造：
1. **先做减法**：彻底删除清单 `D-*`，确认无死链与残留引用。
2. **守住底线**：落地新架构与新交互期间，逐条核对 `NN-*` 不回归。
3. **收尾盲测**：明确提醒用户，重构完成后**必须运行 `/pm-review`**，重点核验两件事——**零死入口残留**与**零老约定回归**。

## 放行前自检清单

- 已盘点真实运行入口并识别既有或反向提取的 `NON_NEGOTIABLES`
- 已将“必删冗余 / 保留约定 / 新方案”三栏彻底拆开写入 `.pm/REFACTOR_PLAN.md`
- 已同步更新 `.pm/NON_NEGOTIABLES.md` 并经用户确认
- UI 项目已在对话 Artifact 目录提供可交互前后对比/多版 HTML 原型
- 未在签字前私自改写业务源码
- 已提醒重构完成后运行 `/pm-review` 闭环验证
