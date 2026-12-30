# openAgents

面向 **Antigravity** 的原生可扩展多角色 Agent 插件仓。每个角色套件以独立插件形式存放在 `plugins/` 下，遵循官方 `plugin.json` Schema，可直接通过 `agy plugin validate --strict` 校验并安装到 `$HOME/.gemini/config/plugins`。

## 首期主力插件：`open-pm`（v0.7.0）

有主见、领域无关的通用产品经理 Agent 套件，覆盖产品全生命周期把关：

- **立项减法（`/pm-kickoff`）**：`pm-scout` 竞品侦察 -> `pm-director` 边界拷问与实证定标、1 页 `.pm/SPEC.md` + `.pm/NON_NEGOTIABLES.md` -> UI 项目多版可交互 HTML 原型拍板。
- **半成品手术（`/pm-refactor`）**：逆向提取隐性约定与规范主交互面基线，输出 `.pm/REFACTOR_PLAN.md`，分清必删冗余、必保承诺与范式替换方案。
- **独立盲测（`/pm-review`）**：预采共享证据包（`collect_evidence.mjs`）-> 三级复验分档（Tier 1 双席并行 / Tier 2 Scope Lock / Tier 3 尾项定向收口），依据 SSOT `veto-rubric.md`（六大通用产品公理 + V1–V8 红线）与运行载体边界校验一票否决。

详情见 [plugins/open-pm/README.md](plugins/open-pm/README.md)。

## 30 秒安装与校验

```bash
# 1. 运行静态结构、权限边界、相对路径、卫生与负例校验
./scripts/verify.sh

# 2. 校验并以 symlink 模式安装到本地 Antigravity 插件目录（支持 --mode copy 与 --force）
./scripts/install-agy-plugin.sh

# 3. 验证实时注册状态（检查 plugin list --json、agents 与 skills）
./scripts/verify.sh --live
```

安装完成后，打开 Antigravity App 的 `Plugins -> Installed` 即可看到 **Open PM**；如需在会话中直接选择 `pm-director` 等自定义 Agent，请使用 **Software Engineering** 布局。

## 目录结构

```text
openAgents/
├── README.md
├── .gitignore
├── scripts/
│   ├── install-agy-plugin.sh
│   └── verify.sh
└── plugins/
    └── open-pm/
        ├── plugin.json
        ├── README.md
        ├── assets/
        │   └── logo.svg
        ├── agents/
        │   ├── pm-scout.md
        │   ├── pm-director.md
        │   └── pm-critic.md
        └── skills/
            ├── pm-kickoff/
            │   ├── SKILL.md
            │   └── references/
            │       ├── contract-templates.md
            │       └── lenses/
            │           ├── desktop-app.md
            │           ├── web-and-mcp-ui.md
            │           ├── ops-and-console.md
            │           ├── creative-and-content.md
            │           └── oss-devtool.md
            ├── pm-refactor/
            │   └── SKILL.md
            └── pm-review/
                ├── SKILL.md
                ├── scripts/
                │   └── collect_evidence.mjs
                └── references/
                    └── veto-rubric.md
```

## 新增下一个角色插件

按同样范式横向扩展（例如 `open-designer`、`open-architect`、`open-qa`）：

1. 在 `plugins/<plugin-name>/` 下创建 `plugin.json`（严格声明 `$schema` 与标准字段，不添加未知顶层字段）。
2. 在 `assets/logo.svg` 添加 1:1 透明背景、亮暗双主题可读的极简图标。
3. 按需编排 `agents/*.md`（严格使用官方工具名并收紧最小写权限）与 `skills/<skill-name>/SKILL.md`（`name` 与目录名一致）。
4. 编写面向 Antigravity Plugins UI 的 `plugins/<plugin-name>/README.md`。
5. 运行 `agy plugin validate --strict plugins/<plugin-name>` 与 `./scripts/install-agy-plugin.sh --plugin <plugin-name>` 完成校验和挂载。
