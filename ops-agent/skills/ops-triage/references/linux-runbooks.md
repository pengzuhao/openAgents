# Linux 单机与节点 5 大核心排障 Runbook

所有命令默认面向 L0 有界只读，执行时建议外层包 `timeout 10` 并留意 `set -o pipefail`。

## Runbook 1：性能分层排障（CPU / 内存 / PSI / I/O / cgroup v2）

```bash
# G0 基础与内核虚拟化
uname -a && nproc && systemd-detect-virt 2>/dev/null || true
# G1 CPU 与负载（3 样本，禁单次定因）
uptime && timeout 10 vmstat 1 3
# 如有 sysstat
timeout 10 mpstat -P ALL 1 3
# G2 内存 / swap / PSI / OOM
free -m && swapon --show
for f in /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io; do
  [ -r "$f" ] && echo "=== $f ===" && cat "$f" || echo "$f: 不适用"
done
journalctl -k --since "60 min ago" -n 80 --no-pager 2>/dev/null | grep -iE 'oom|killed process|out of memory|hung_task' || true
# G4 I/O 与 D 状态
timeout 10 iostat -xz 1 3
ps -eo stat,pid,ppid,wchan:24,comm | awk '$1 ~ /^D/ {print}' | head -n 40
# G6 cgroup v2 限额（容器/关键 unit 替换为实际路径）
CG="/sys/fs/cgroup"
for k in cpu.max cpu.stat memory.max memory.current memory.events pids.current pids.max; do
  [ -r "$CG/$k" ] && echo "--- $k ---" && cat "$CG/$k"
done
```

## Runbook 2：进程 / systemd / cgroup / fd / socket 与 OOM 归属

```bash
# CPU/内存 Top15（带启动时间防 PID 复用误判）
ps -eo pid,ppid,lstart,pcpu,pmem,rss,stat,unit,comm --sort=-pcpu | head -n 16
ps -eo pid,ppid,lstart,pcpu,pmem,rss,stat,unit,comm --sort=-rss  | head -n 16
# 僵尸进程与父链
ps -eo pid,ppid,stat,comm | awk '$3 ~ /^Z/ {print}' | head -n 30
# 指定 PID 归属与打开句柄统计（将 <PID> 替换为目标 PID）
cat /proc/<PID>/cgroup 2>/dev/null || true
ls -1 /proc/<PID>/fd 2>/dev/null | wc -l
ss -tunp | grep "pid=<PID>," | head -n 40
# systemd unit 近期状态与重启次数
systemctl show <UNIT> -p ActiveState,SubState,NRestarts,MemoryCurrent,CPUUsageNSec,ExecMainStatus
```

## Runbook 3：磁盘 / inode / deleted fd / 日志 / 容器卷分级清理

```bash
# 空间与 inode 双查
df -hT && df -ih
# 定位大目录（有界深度，禁止无边界 find /）
timeout 10 du -xh --max-depth=2 /var 2>/dev/null | sort -hr | head -n 20
# 已删除但仍被进程占用的大文件（deleted fd）
timeout 10 lsof +L1 2>/dev/null | awk 'NR==1 || $7 > 10485760' | head -n 30
# journald 与容器占用
journalctl --disk-usage 2>/dev/null || true
docker system df 2>/dev/null || true
```

**清理分级**（执行删除前一律转交 `ops-change` 出变更单，禁通配符）：
- **S0 观察**：仅统计空间与归属。
- **S1 低风险**：可重建的缓存/已轮转归档（明确到具体路径与保留天数）。
- **S2 中风险**：业务日志截断（确认句柄进程是否支持 reload/reopen）、未使用镜像清理。
- **S3 高风险**：数据卷、活跃数据库/WAL、不明业务目录（需业务方与 L4 级复核）。

## Runbook 4：网络 / 路由 / DNS / 防火墙 / NTP 排障

```bash
ip -br addr && ip route show && ip rule show
ss -tulpn | head -n 60
cat /etc/resolv.conf
dig +time=2 +tries=1 <DOMAIN> 2>/dev/null || getent hosts <DOMAIN>
timeout 5 nc -zv -w 2 <HOST> <PORT>
# 只读防火墙规则（按实际栈二选一）
nft list ruleset 2>/dev/null | head -n 100 || iptables -S 2>/dev/null | head -n 100
timedatectl status 2>/dev/null || chronyc tracking 2>/dev/null || true
# 连接状态统计与网卡错包/丢包
ss -s && ip -s link | head -n 80
```

## Runbook 5：单机容器排障（Docker / containerd）

```bash
# Docker
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' | head -n 40
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}' | head -n 30
docker inspect <CONTAINER> --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} RestartCount={{.RestartCount}} StartedAt={{.State.StartedAt}}'
docker logs --tail 100 --timestamps <CONTAINER> 2>&1 | tail -n 100
# containerd / crictl（节点运行时）
crictl ps -a 2>/dev/null | head -n 40 || true
crictl inspect <CONTAINER_ID> 2>/dev/null | head -n 80 || true
```

## 发行版差异提示（Ubuntu/Debian vs RHEL/Alibaba Cloud Linux/Rocky）

| 能力 | Debian / Ubuntu (`apt`/`dpkg`) | RHEL / Alibaba Cloud Linux / Rocky (`dnf`/`rpm`) |
| --- | --- | --- |
| 查包归属文件 | `dpkg -S /path/to/file` | `rpm -qf /path/to/file` |
| 近期变更包 | `grep " install \| upgrade " /var/log/dpkg.log \| tail -n 30` | `rpm -qa --last \| head -n 30` |
| 校验包完整性 | `dpkg -V <pkg>` | `rpm -V <pkg>` |
| 默认防火墙 | `ufw status verbose` / `nft` | `firewall-cmd --list-all` / `nft` |
| 强制访问控制 | `aa-status` (AppArmor) | `getenforce` (SELinux) |

> 提示：执行包管理排查前先读 `/etc/os-release`，避免在 RHEL 系主机误用 `apt/dpkg` 或在 Debian 系误用 `dnf/rpm`。

## 常见误判清单（24 条防幻觉守卫）

1. **单次 `top`/`free` 不定因**：瞬时毛刺不是瓶颈，必须看 3–5 样本趋势与 PSI。
2. **OOM victim ≠ 内存泄漏凶手**：内核常杀占用高或 `oom_score_adj` 高的进程，未必是增长最快的进程。
3. **宿主 `free` ≠ 容器可用内存**：容器以 cgroup `memory.max` / `memory.current` 为准。
4. **高 `load` ≠ CPU 忙**：大量 `D` 状态（不可中断睡眠）同样推高 load average。
5. **`iowait` 高 ≠ 本地盘故障**：也可能是 NFS/CIFS/云盘限速或远端存储抖动。
6. **`du` 远小于 `df` ≠ 盘坏了**：优先查 deleted fd（`lsof +L1`）、挂载点遮盖与保留块（ext4 默认 5%）。
7. **磁盘空间够但报 `No space left on device`**：立即查 inode（`df -ih`）与配额。
8. **`truncate`/清空文件前不看句柄模式**：若应用以非 append 打开文件，清空后偏移量不归零会导致空洞或继续占空间。
9. **PID 复用误判**：排查跨分钟记录时同时核对 `lstart` 与 `/proc/<pid>/cmdline`，不能只认 PID。
10. **僵尸进程（`Z`）无法 `kill -9`**：它已退出，必须处理其父进程或等待回收。
11. **`cpu.stat` 的 `nr_throttled` 高不一定宿主 CPU 满**：往往是容器 `cpu.max` quota 设置过小。
12. **`ExitCode 137` 不一定是 OOM**：也可能是外部 `SIGKILL`、优雅停机超时被强杀或人工 kill，必须核对 `OOMKilled` 与内核日志。
13. **`rc=0` ≠ 检查正常**：管道 `cmd | head` 吞掉上游错误码，或工具空输出/权限不足被掩盖。
14. **DNS 通 ≠ 业务连通**：需分步核对解析、TCP 建连、TLS 握手与 HTTP 应用层。
15. **`ss` 看不到进程名/PID**：非 root 运行时隐藏归属，应标 `无权限`，不要推断「没人监听」。
16. **防火墙规则存在 ≠ 生效**：需核对链顺序、`iptables-nft` 与 `iptables-legacy` 混用、以及云安全组。
17. **时间偏差会导致假故障**：TLS 报错、签名失效、日志乱序先看 `timedatectl` / `chronyc`。
18. **`TIME_WAIT` 多 ≠ 端口泄漏**：短连接高并发下属正常现象，重点看是否触发 `EADDRNOTAVAIL` 与连接复用。
19. **页缓存（`buff/cache`）高 ≠ 内存泄漏**：看 `MemAvailable` 与回收压力，而非 `free` 列。
20. **`steal` (`st`) 高不是进程问题**：云虚机被宿主机抢占算力，查虚拟机配额/宿主机负载。
21. **容器内 `ps` 看不到宿主全局**：命名空间隔离导致视角缺失，不要凭容器内低负载否定整机瓶颈。
22. **相关事件同分钟出现 ≠ 因果**：必须给出指向对象的日志/dump 或复现验证路径。
23. **服务 `active (running)` ≠ 健康**：需结合监听端口、健康探针、`NRestarts` 与业务错误率。
24. **不适用 ≠ 工具缺失 ≠ 正常**：例如无 swap 记 `不适用`，缺 `iostat` 记 `工具缺失`，严禁合并写「未见异常」。
