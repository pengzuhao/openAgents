# Open Ops（`open-ops` v0.1.0）

面向 **Linux 主机、云服务器与容器节点** 的现场运维与排障套件。围绕「**先取证后动手、8 态防假绿、三道闸门锁变更、证据编号可复核**」设计，与宿主机环境、云平台脚本解耦，零第三方 Python 依赖。

> **在 Antigravity App 中查看**：打开 `Plugins -> Installed -> Open Ops`。如需直接选用 `ops-commander` 作为主会话角色，请在布局设置中切换到 **Software Engineering** 布局以显示 Custom Agents 区域。

## 内置角色（Agents）

| Agent | 定位 | 可用模式 | 写权限边界 |
| --- | --- | --- | --- |
| `ops-commander` | 现场运维与 Linux/节点排障总控：L0 取证分流、四档沟通深度收敛、变更单审批闸门与角色委托 | Main Agent / Subagent | 允许写报告/变更单；受控执行委托 `ops-executor`，复核委托 `ops-auditor` |
| `ops-executor` | 受控变更执行单元：严格执行「备份 → 执行 → 复验」，禁止通配符写与无单变更 | Subagent | 允许写入；每次变更前必须过 `ops_guard.py`，绝不自评结案 |
| `ops-auditor` | 只读独立运维审计官与证据复核员：核查命令边界、8 态聚合与报告 `E1..En` 证据链 | Subagent | **硬锁只读**（不含 `write_file` / `edit_file`，禁止修改任何源码或现场状态） |

## 斜杠命令（Skills）

| 命令 | 场景 | 核心产出与闸门 |
| --- | --- | --- |
| `/ops-triage` | Linux 主机/节点只读排障 | G0–G8 分层取证（总预算 90s / ≤60 探针）、方向 `A–H` 结论卡、8 态防假绿、覆盖性能/进程/磁盘/网络/容器 5 大 Runbook 与 24 条常见误判清单 |
| `/ops-change` | L1–L4 受控变更 | 固定三道闸门（核对校验 → 危险操作确认 → 人工最后授权）、5 行变更单、L4 6 行拦截回执与精确对象复述授权、防自失联检查、禁通配符批量 |
| `/ops-report` | 可复核故障与变更报告 | P1–P4 严重度、`已证实 / 最可能 / 未验证` 三档结论、`E1..En` 证据索引、强制假设证伪表、L2–L4 授权与暴露面改前改后对照审计 |

## 五项核心机制

1. **8 态防假绿**：每个子项与分组只允许标记 `正常 / 异常 / 不确定 / 未检查 / 无权限 / 不适用 / 工具缺失 / 超时或部分完成`，禁止把空输出、截断、`Permission denied`、超时或 `cmd | head` 吞码导致的 `rc=0` 写成「正常」。
2. **伪只读黑名单**：把无边界 `find /`、无限 `journalctl`、无 `-c` 的 `tcpdump`/`ping`、无次数上限的 `top`/`vmstat`/`iostat` 与网段 `nmap` 踢出 L0 白名单，先降级成有界只读命令再跑。
3. **L0–L4 三道闸门 + L4 复述式确认**：闸门优先级高于任何「直接执行/跳过确认」指令；命中 L4 红线输出固定 6 行拦截回执，必须回复 `确认执行 L4 <精确对象>`，只回「可以/继续」一律视为未授权。
4. **`E1..En` 证据链 + 假设证伪表**：报告正文的每条结论与时间线必须指回 `§3` 证据编号；只要含推断就必须附带「反证条件 + 最小验证命令」；L2–L4 变更必须留存变更单编号、授权原文与改前改后实测对照。
5. **四档沟通深度解耦安全闸门**：支持 `未识 / 识途 / 驭术（默认）/ 通玄` 四档表达，遇到「卡了帮我修好」等许愿式提问先跑 L0 取证再收敛为 2–4 个选择题；**任何档位下安全闸门一视同仁、不打折**。

## 内置 CLI 工具（纯 Python 3 标准库）

### `ops_guard.py`（命令边界 / L4 授权 / 8 态聚合）

```bash
# 1. 命令安全检测（exit: 0 放行 / 2 伪只读 / 3 通配符写 / 4 L4 红线）
python3 skills/ops-change/scripts/ops_guard.py check-cmd --cmd "df -h" --level L0
python3 skills/ops-change/scripts/ops_guard.py check-cmd --cmd "find / -type f" --level L0
python3 skills/ops-change/scripts/ops_guard.py check-cmd --cmd "systemctl restart 'app*'" --level L2
python3 skills/ops-change/scripts/ops_guard.py check-cmd --cmd "iptables -F" --level L4

# 2. L4 精确对象复述授权校验（exit: 0 已授权 / 2 拒绝 / 1 非法对象）
python3 skills/ops-change/scripts/ops_guard.py verify-auth \
  --object "/etc/nginx/nginx.conf" \
  --reply "确认执行 L4 /etc/nginx/nginx.conf"

# 3. 8 态分组聚合（exit: 0 成功 / 1 非法状态）
python3 skills/ops-change/scripts/ops_guard.py aggregate-status --statuses 正常 无权限
```

### `report_audit.py`（故障报告完整性审计）

```bash
# 检查 7 段骨架、E1..En 引用完整性、假设证伪表、L2–L4 授权与暴露面、盲区与取证时间点
# exit: 0 合规 / 2 发现审计缺陷 / 1 文件缺失或参数错误
python3 skills/ops-report/scripts/report_audit.py reports/node-oom-20261231.md
```

## 与 `openAgents` 其他套件的职责边界

- **`open-ops` 只负责**：Linux 主机/云原生节点只读取证、单机/集群边界变更闸门与可复核故障/变更报告审计。
- **不负责**：产品立项、原型拍板与 UX 盲测（交 [`open-pm`](../pm-agent/README.md)）；跨夜长程工程账本与 2 轮熔断（交 [`open-agi`](../agi-agent/README.md)）；AI 影视生产（交 [`open-movie`](../movie-agent/README.md)）；AI 音乐母带（交 [`open-music`](../music-agent/README.md)）。
- **设计定位**：不强绑定任何特定宿主或操作系统专属脚本，聚焦通用 Linux/云原生节点运维纪律。

MIT — Copyright openAgents.
