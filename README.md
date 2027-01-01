# openAgents

面向 **Antigravity** 的原生可扩展多角色 Agent 插件仓。仓库顶层按领域套件目录组织（`pm-agent/`、`movie-agent/`、`music-agent/`、`agi-agent/`、`ops-agent/`），每个就绪套件自带 `plugin.json`，遵循官方 Schema，可通过 `agy plugin validate --strict` 校验并安装到 `$HOME/.gemini/config/plugins`。

## 五套件正交定位矩阵

| 套件目录 | Manifest 名 | 定位 | 核心职责 | 硬边界 | Agents & Skills |
| --- | --- | --- | --- | --- | --- |
| [`pm-agent/`](pm-agent/README.md) | `open-pm` (v0.8.0) | 通用产品经理 | 立项减法、实证默认决策、`.pm/*` 动态契约、HTML 原型拍板、零上下文盲测 UX/契约验收（六公理 + V1–V8） | 不改业务源码；不做多套件元编排、worktree 执行、跨夜状态账本，也不管影视/音乐生产参数 | Agents: `pm-scout`, `pm-director`, `pm-critic`<br>Skills: `/pm-kickoff`, `/pm-refactor`, `/pm-review` |
| [`movie-agent/`](movie-agent/README.md) | `open-movie` (v0.1.0) | AI 影视制片厂 | 全本长篇分集改编、分镜/配音多音字与字数守卫、解耦并发 GPU 拍摄与尾队重试、`-14 LUFS` 音画同步后期与双轨 QC | 不做通用产品立项、盲测 UX 契约评审或跨套件元编排 | Agents: `movie-director`, `movie-producer`, `movie-qc`<br>Skills: `/movie-script`, `/movie-shoot`, `/movie-post` |
| [`music-agent/`](music-agent/README.md) | `open-music` (v0.1.0) | AI 音乐工作站 | 歌单品味聚类与反 AI 套话作词、Phase 0 开源模型盲听选型、声明式多轨编曲、96k/192k 24-bit 无损 FLAC 母带与质检 | 不做通用产品立项、盲测 UX 契约评审或跨套件元编排 | Agents: `music-composer`, `music-producer`, `music-master-qc`<br>Skills: `/music-compose`, `/music-produce`, `/music-master` |
| [`agi-agent/`](agi-agent/README.md) | `open-agi` (v0.2.0) | 轻量跨夜护栏 | **仅用于跨夜/长程无人值守工程**：睡前一次预授权、跨套件路由、`.agi/STATE.json` 续跑账本、客观校验与 2 轮熔断、发版卫生 | 不干涉日常开发规划；不内置第二套 PM 红线/UX 盲测 rubric（委托 `open-pm`）；不重复影视/音乐工艺 | Agents: `agi-commander`, `agi-builder`, `agi-verifier`<br>Skills: `/agi-run`, `/agi-resume`, `/agi-ship` |
| [`ops-agent/`](ops-agent/README.md) | `open-ops` (v0.1.0) | 现场运维排障 | Linux 主机/节点 G0–G8 有界只读排障、8 态防假绿、伪只读黑名单、L0–L4 三道变更闸门与 L4 复述授权、`E1..En` 可复核故障报告 | 不做产品立项、UX 盲测或跨夜账本；不强绑定特定宿主或 OS 专属脚本；`ops-auditor` 硬禁写权限 | Agents: `ops-commander`, `ops-executor`, `ops-auditor`<br>Skills: `/ops-triage`, `/ops-change`, `/ops-report` |

> 各套件独立安装、互不重叠：只读裁判节点（`pm-critic`、`movie-qc`、`music-master-qc`、`agi-verifier`、`ops-auditor`）均硬禁 `write_file` / `edit_file`；侦察节点（`pm-scout`）同时硬禁 `run_command`。

## 30 秒安装与校验

```bash
# 1. 运行全仓静态校验（Schema、LICENSE/.gitignore、权限边界、全局唯一性、全仓相对链接、Python 语法、CLI 正反例冒烟、防泄露扫描与负例测试）
./scripts/verify.sh

# 2. 一次性校验并以 symlink 模式安装全部 5 个套件到本地 Antigravity 插件目录
./scripts/install-agy-plugin.sh --all

#    也可按目录名或 manifest 名单独安装某一套件（支持 --mode copy 与 --force）
./scripts/install-agy-plugin.sh --plugin pm-agent

# 3. 验证实时注册状态（逐一核查 plugin list --json、enabled、agents 与 skills）
./scripts/verify.sh --live
```

安装完成后，打开 Antigravity App 的 `Plugins -> Installed` 即可看到已安装套件；如需在会话中直接选用 `pm-director`、`movie-director`、`music-composer`、`agi-commander`、`ops-commander` 等自定义 Agent，请在布局设置中切换到 **Software Engineering** 布局。

## 目录结构

```text
openAgents/
├── README.md
├── LICENSE
├── .gitignore
├── scripts/
│   ├── install-agy-plugin.sh          # 支持 --all / --plugin / --mode / --force
│   └── verify.sh                      # 支持 --fast / --live：全仓链接、LICENSE/.gitignore 与 4 个 Python 工具 CLI 正反例冒烟
├── pm-agent/                          # open-pm v0.8.0
│   ├── plugin.json
│   ├── README.md
│   ├── assets/logo.svg
│   ├── agents/
│   │   ├── pm-scout.md
│   │   ├── pm-director.md
│   │   └── pm-critic.md
│   └── skills/
│       ├── pm-kickoff/                # SKILL.md + contract-templates.md + 5 domain lenses
│       ├── pm-refactor/               # SKILL.md
│       └── pm-review/                 # SKILL.md + collect_evidence.mjs + veto-rubric.md
├── movie-agent/                       # open-movie v0.1.0
│   ├── plugin.json
│   ├── README.md
│   ├── assets/logo.svg
│   ├── agents/
│   │   ├── movie-director.md
│   │   ├── movie-producer.md
│   │   └── movie-qc.md
│   └── skills/
│       ├── movie-script/              # SKILL.md + script-and-voice-rules.md + polyphone_check.py
│       ├── movie-shoot/               # SKILL.md + gpu-pipeline-runbook.md + shot_manifest_tool.py
│       └── movie-post/                # SKILL.md + post-and-qc-rubric.md
├── music-agent/                       # open-music v0.1.0
│   ├── plugin.json
│   ├── README.md
│   ├── assets/logo.svg
│   ├── agents/
│   │   ├── music-composer.md
│   │   ├── music-producer.md
│   │   └── music-master-qc.md
│   └── skills/
│       ├── music-compose/             # SKILL.md + taste-and-songwriting.md
│       ├── music-produce/             # SKILL.md + open-model-shootout.md
│       └── music-master/              # SKILL.md + mastering-flac-spec.md + audio_qc.py
├── agi-agent/                         # open-agi v0.2.0
│   ├── plugin.json
│   ├── README.md
│   ├── assets/logo.svg
│   ├── agents/
│   │   ├── agi-commander.md
│   │   ├── agi-builder.md
│   │   └── agi-verifier.md
│   └── skills/
│       ├── agi-run/                   # SKILL.md + routing/preflight/convergence refs + state_ledger.py
│       ├── agi-resume/                # SKILL.md
│       └── agi-ship/                  # SKILL.md
└── ops-agent/                         # open-ops v0.1.0
    ├── plugin.json
    ├── README.md
    ├── assets/logo.svg
    ├── agents/
    │   ├── ops-commander.md
    │   ├── ops-executor.md
    │   └── ops-auditor.md
    └── skills/
        ├── ops-triage/                # SKILL.md + 8-state & linux-runbooks refs
        ├── ops-change/                # SKILL.md + change-gates-and-redlines ref + ops_guard.py
        └── ops-report/                # SKILL.md + report-template ref + report_audit.py
```

## 新增下一个角色插件

按同样范式在顶层 `<suite>-agent/` 目录横向扩展：

1. 在 `<suite>-agent/` 下创建 `plugin.json`（严格声明 `$schema` 与标准字段，不添加未知顶层字段）。
2. 在 `assets/logo.svg` 添加 1:1 透明背景、亮暗双主题可读的极简图标。
3. 编排 `agents/*.md`（仅使用官方工具名并收紧最小写权限，确保全局 `name` 唯一）与 `skills/<skill-name>/SKILL.md`（`name` 与目录名一致且全局唯一）。
4. 辅助脚本优先使用 Python 3 标准库，避免引入第三方依赖；严禁写入硬编码个人路径或私有项目信息。
5. 运行 `./scripts/verify.sh` 与 `./scripts/install-agy-plugin.sh --plugin <suite>-agent` 完成校验与挂载（二者均会自动发现所有含 `plugin.json` 的顶层套件目录）。
