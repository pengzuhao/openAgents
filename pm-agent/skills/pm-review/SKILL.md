---
name: pm-review
description: "零上下文双席位毒舌产品盲测验收：按 V1–V8 红线与 NON_NEGOTIABLES 契约独立验货并输出去重 P0/P1 整改清单。触发词：产品验收、盲测、体验评审、上线前验货、V1-V8、红线检查、复核、pm-review、product review、blind test、UX audit、QA gate。"
---

# pm-review — 尾部独立盲测验收（v0.8.0）

目标：发版前用**零开发包袱**的独立验收官，基于真实运行证据与 `references/veto-rubric.md`（通用六公理、V1–V8 红线、评分锚点与安慰剂黑名单唯一 SSOT）执行冷血验货。

## 零上下文隔离铁律（CRITICAL）

调用 `pm-critic` 时，**严禁传入**开发过程聊天记录、实现思路、踩坑心路或“重点看哪里没问题”的引导词。**仅允许传入**：
1. 项目路径 / 真实 URL / 打包产物路径（优先真实运行态 + 真实混合数据；多端项目须附双端地址或产物以便同源对账）
2. **共享冷证据包**：Step 0 预采生成的 `evidence.json` + 基础关键帧（`≤6` 张）+ 3 行环境指纹（Playwright 路径、scratch 目录、客观测试/包体摘要）
3. `.pm/SPEC.md` 与 `.pm/NON_NEGOTIABLES.md`（无则注明“无契约文档”）；Round-2 起另附 `.pm/FINDINGS.md`
4. 匹配领域镜片 `../pm-kickoff/references/lenses/*.md` 与 `references/veto-rubric.md`

> 合成压测数据仅用于测搜索、筛选、直达、溢出与性能，严禁拿压测极限值倒逼日常默认视图折叠或隐藏用户自有资产。

## Step 0：证据预采分离（1 次采集，双席共享）

派发 `pm-critic` 前先跑 1 次 `scripts/collect_evidence.mjs`，采集三视口（`1280×800` / `780×800` / `390×844`）基础截图、横向溢出、控件碰撞（`overlappingControls`）、媒体真出帧（`mediaAudit`）、热区高度、`console`/`pageerror`/HTTP `>= 400` 与 Service Worker 状态，落盘至 `<session-scratch>/evidence/`：

```bash
node scripts/collect_evidence.mjs \
  --url http://127.0.0.1:4173/ \
  --out <session-scratch>/evidence \
  --repo <target-repo-dir>
  # 可选：--executable-path "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
```

客观构建/单测/包体检查同样只跑 1 次随包下发。多交互面项目须在同一真实数据源下分别采集主交互面（Canonical）与受限次级面以便 Seat-2 对账。

## 三级复验分档与选模

| 档位 | 适用场景 | 编排与席位 | 模型与轮次预算 |
| --- | --- | --- | --- |
| **Tier 1（全量双席盲测）** | 新产品上线、大版本、首轮 `/pm-review` | Step 0 预采 + **双席并行** `pm-critic` | `pro`；每席 **`≤ 12` 轮**，审图 **`≤ 6–8` 张**（`medium`） |
| **Tier 2（Scope Lock 复验）** | Round-2 复验（`≥ 3` 项 `OPEN` 或含 UI/架构大改） | 重跑 Step 0 预采 + **仅核验 `OPEN` 项与回归**（无 UI 改动可降单席） | 纯逻辑/回归切 **`flash`**；每席 **`≤ 6` 轮** |
| **Tier 3（尾项定向收口）** | 仅剩 `≤ 2` 个局部确定性 Bug | **不重跑双席**；1 个定向断言 + 1–2 张实拍图闭环 | 脚本 / 低延迟 verifier |

## 双席位并行盲测（Tier 1 默认）

| 席位 | 角色 | 盲测重心（不重复劳动） |
| --- | --- | --- |
| Seat-1 | `Stranger-User` | 3 秒理解、第一分钟顺手度、信息架构、重叠/拥挤/噪音/廉价味、是否默认藏资产、机械“一刀切”阈值；**最多补跑 1 个合并探索脚本** |
| Seat-2 | `Contract-Logic-Auditor` | 流程闭环、计数与底层一致、**主交互面（Canonical）→ 受限次级面同源对账**、**同屏区块互斥**、死入口、`NON_NEGOTIABLES` 回归与镜片边界；**复用预采包，不重跑 Seat-1 巡检** |

各席须按 `references/veto-rubric.md` 固定 5 段模板独立输出，并严守审图与轮次预算。

## 汇总裁决与发版边界

裁决门槛（P0 封顶 `≤ 2.5`、P1 封顶 `≤ 4.5`、P2 不阻断、`PASS = 0 P0 + 0 P1 + 双席均分 ≥ 7.0`）严格按 `references/veto-rubric.md` 执行，双席冲突取最严。汇总输出须含：
1. 总结论（`PASS` / `FAIL`）、双席得分、聚合最终得分与封顶原因
2. 去重后的 **P0 / P1 阻断清单**（精确到页面/控件/动作/预期）与 **P2 非阻断建议**
3. 未验证项列表与 **双模式 `V8` 口径**：
   - **发版门禁（Release Gate）**：任何关键路径 `unverified` 或虚报完成均触发 P0 `V8-UnverifiedClaim` 并严格阻断 `PASS`。
   - **只读体检（Diagnostic Audit）**：当越界 GUI 点击、重启/杀死在跑用户进程等操作不在授权范围内时，将未覆盖项如实记入验证边界并标注 `unverified`，不得仅因只读边界自触发 `V8` 封顶而掩盖真实 P0/P1 产品缺陷。
4. **验证边界与两段式发版门禁**：未在目标载体实跑时须显式标注验证边界（如仅完成部分载体验证）；跨端/原生包默认先本地打包并提交供用户目标端冒烟确认，再推公开 Release。

## 有界返工闭环与收敛协议

1. **改造分流**：`[局部修复]` 确认后直改；`[范式替换]` / 主布局或列表可见性重排须先写明 **「主交互面基线 + 必保资产 + 改前默认可见 → 改后默认可见 + 排序规则」** 并经确认后再改。
2. **整改前反证复核闸门（Pre-Fix Counter-Evidence Gate）**：将任何涉及「接活遗留配置」「隐藏现有高频可见信息」「删除入口」的 P0/P1 转化为代码修改计划前，编排者**必须**先执行 3 项复核：
   - ① 全仓符号引用追溯 + `git log -S` 历史归属溯源，确认该字段/开关的真实原属组件；
   - ② 核查真实运行态/存量用户配置当前取值，预判生效后的首秒视觉影响（是否会导致活跃核心指标静默消失）；
   - ③ 若证实系望文生义或归属错判，直接标记 `REJECTED-FALSE-POSITIVE` 并附反证说明，严禁盲目按误报改代码。
3. **达标即停**：达到 `0 P0 + 0 P1 + ≥ 7.0` 立即放行。
4. **第 2 轮起范围冻结（Scope Lock）**：仅核验上轮 P0/P1 修复与新回归，新冒出的主观偏好记 `DEFER-P2`。
5. **Finding Ledger（`.pm/FINDINGS.md`）**：登记 `ID | 级别 | 决策态 | 机器可验断言`。决策态枚举：`ACCEPT` / `DEFER-P2` / `REJECTED-FALSE-POSITIVE` / `NEEDS-VERIFY` / `VERIFIED`。有实证 P0/P1 默认 `ACCEPT`，缺乏调用链与历史归属实证的疑似配置问题记 `NEEDS-VERIFY`，反证成立的误报记 `REJECTED-FALSE-POSITIVE`，P2 默认 `DEFER-P2`；齐备「代码已改 + 自动断言绿 + 实跑/截图证据」才翻为 `VERIFIED`。
6. **2 轮硬封顶与熔断**：同一问题连续 2 轮未过立即升级交用户拍板。
7. **自动化沉淀**：高频硬伤修复后同步沉淀为单测 / E2E 用例，避免每轮重耗模型复查。
