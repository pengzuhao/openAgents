---
name: ops-triage
description: Linux 主机/云服务器/容器节点的 G0–G8 有界 L0 只读排障与性能分级。强制 8 态防假绿、伪只读黑名单、3–5 样本窗口与方向 A–H 结论卡，覆盖性能/进程/磁盘/网络/容器 5 大 Runbook。
---

# `/ops-triage` — Linux 主机与节点分层只读排障

用于对单台 Linux 主机、ECS 或 K8s Node 执行**有界、可复核、不打挂现场**的 L0 只读取证。加载即 L0，默认直接执行有界查询，无需先问「可以开始吗」。

## 1. 结论卡与分流（结论先行）

回复第一段固定先给结论，原始输出与命令放后面：

> **结论**：方向 `<A–H>`；已验证：`<1–2 条可复核证据>`；未验证：`<盲区、未检查项>`；下一步：`<L0 补证或 L1–L4 变更提案>`。

| 方向 | 含义 | 核心证据组合 |
| --- | --- | --- |
| **A. CPU 持续饱和** | 算力持续打满、任务排队 | G1 `load/nproc`、`vmstat` `r`/`us`/`sy`、PSI CPU、G3 TopN |
| **B. 内存/swap 压力或 OOM** | 内存紧张触发回收/换页/杀进程 | G2 `MemAvailable`、swap in/out、PSI memory、OOM 日志、G6 cgroup |
| **C. I/O 延迟与 D 状态阻塞** | 任务卡在等待本地/远端存储 | G4 `vmstat` `wa`/`b`、`iostat` `await`/`util`、PSI io、D 状态 |
| **D. load 高但 CPU 不忙** | 可运行或不可中断任务多，算力空闲 | G1 `load` 与 `r`、G4 D 状态、G5 内核锁/驱动、`steal` |
| **E. 单进程/线程热点或失控** | 个别进程/线程吃满资源 | G3 TopN 进程与线程、`pidstat`、对照整机 G1/G2 |
| **F. cgroup/容器限额** | 宿主空闲但容器被节流或触顶 | G6 `cpu.max`/`cpu.stat`、`memory.max/current/events`、`pids` |
| **G. 内核/硬件/虚拟化异常** | 降频、MCE、steal、驱动或内核报错 | G5 `dmesg`/journal 内核日志、`lscpu`、虚拟化与热区 |
| **H. 证据不足/未定因** | 关键组无权限、缺工具、超时或冲突 | 状态表含非 `正常` 盲区态；写清补证路径 |

## 2. G0–G8 固定执行顺序

1. **G0 范围与能力基线**：OS/内核/虚拟化、是否 root、可用工具（`vmstat`/`iostat`/`pidstat`/`ss`/`docker`/`crictl`）、总预算 **90s**、顶层探针 **≤60**、单命令默认上限 **120 行 / 64 KiB**。
2. **G1 CPU 与负载**（3–5 样本窗口，禁止单次快照定因）。
3. **G2 内存 / swap / PSI / OOM**。
4. **G3 TopN 进程 / 线程 / 归属**（PID + 启动时间 + cgroup/systemd/容器 + fd/socket）。
5. **G4 磁盘 / inode / deleted fd / I/O 与 D 状态**。
6. **G5 内核 / 虚拟化 / 网络连通 / 路由 / DNS / NTP**。
7. **G6 cgroup v2 与单机容器运行时**（Docker/containerd）。
8. **G7 时间窗交叉验证**：检查各组证据是否互相矛盾，避免「相关即因果」。
9. **G8 8 态汇总与结论卡**：用 [`../ops-change/scripts/ops_guard.py`](../ops-change/scripts/ops_guard.py) `aggregate-status` 聚合组状态。

> **「未发现瓶颈」成立条件**：G0 工具与权限充足、G1/G2/G4 各有 ≥3 个完整样本、G3/G5/G6/G7 复核一致。少一项只能写「未发现异常线索」，不能写成「系统没有问题」。

## 3. 必读纪律与 Runbook

- 8 态判定、伪只读黑名单、预算截断、四档沟通深度与许愿式提问收敛：[`references/eight-state-and-readonly.md`](references/eight-state-and-readonly.md)
- 5 大领域 Runbook（性能 / 进程 / 磁盘 / 网络 / 容器）、Ubuntu/Debian 与 RHEL/Alibaba Cloud Linux 包管理对照、24 条常见误判清单：[`references/linux-runbooks.md`](references/linux-runbooks.md)

## 4. 与变更和报告的衔接

- 一旦需要任何 `>L0` 动作（`kill`/`renice`/重启服务/清理文件/改 `sysctl`/改防火墙），立刻停止并转交 [`../ops-change/SKILL.md`](../ops-change/SKILL.md) 走三道闸门。
- 排障需要落盘复盘或交接时，转交 [`../ops-report/SKILL.md`](../ops-report/SKILL.md) 输出带 `E1..En` 证据链与假设证伪表的报告。
