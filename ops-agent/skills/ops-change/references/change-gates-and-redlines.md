# 变更闸门分级、模板与 L4 高危红线

## 1. L0–L4 风险分级矩阵

| 级别 | 范围 | 前置条件（缺一不可） |
| --- | --- | --- |
| **L0** | 纯只读查询（受伪只读黑名单约束）；仅允许写诊断报告 | 免授权直接执行，严格带超时与采样/条数上限 |
| **L1** | 单文件局部配置修改、单条非暴露面参数调整 | 原值备份落盘 + 5 行变更单 + 复验命令 |
| **L2** | 单服务启停/重启（`systemctl restart <精确单元>`）、单机装卸包 | 依赖链已核对 + 中断窗口写明 + 5 行变更单 + 当次确认 + 复验 |
| **L3** | 监听端口、防火墙规则增删、路由/DNS/Hosts、对外暴露面变更 | 暴露面改前改后对照 + 规则快照 + 带外通道确认 + 延时回滚 + 当次确认 |
| **L4** | 磁盘/分区破坏、内核/引导/关键驱动、防火墙清空/默认策略断连、关键进程/权限失控、集群破坏性删除 | 输出 6 行拦截回执 + 用户精确复述 `确认执行 L4 <精确对象>` + 带外通道 + 不可逆项声明 |

## 2. 变更前核对命令集（Linux）

```bash
# 服务依赖、启动类型、退出码、资源
systemctl show <UNIT> -p ActiveState,SubState,UnitFileState,Requires,WantedBy,ExecStart,MainPID,User
# 监听端口与已建立连接（影响面）
ss -tulpn | grep ":<PORT> "
ss -tn state established '( sport = :<PORT> )' | awk 'NR>1 {print $4}' | cut -d: -f1 | sort -u | head -n 30
# 配置文件原值备份（示例）
cp -a /etc/nginx/nginx.conf /etc/nginx/nginx.conf.bak.$(date +%Y%m%d%H%M%S)
# 防火墙快照
nft list ruleset > /tmp/nft-backup.$(date +%Y%m%d%H%M%S).rules
```

## 3. 5 行变更单模板（L1–L4 必出）

```text
定级：           L1 / L2 / L3 / L4（命中的分级依据）
目标：           要解决的具体现象（一句话，不夹带方案）
动作：           完整可复制命令或配置改动（按顺序编号，不含通配符）
影响面/窗口：    主机 / 服务 / 端口 / 暴露面变化 / 预计中断时长 / 谁在用
备份/回滚/复验： 备份落盘路径 + 完整回滚命令 + 复验命令与期望输出
风险：           风险点与不可逆项（L4 须写清哪一项回滚不了）
```

## 4. L4 6 行拦截回执模板（命中红线时输出，停止执行）

```text
【已拦截 · L4】<命中的模式名>
目标对象：   <精确路径/服务名/规则名；禁止通配符>
为什么危险： <会删什么/会断什么/哪种情况回滚不了>
可逆性：     可回滚（备份在哪） / 部分不可逆（哪部分） / 不可逆
替代方案：   <更小的动作；没有就写「无」>
需要你回复： 确认执行 L4 <精确对象>
```

> 若用户回复与 `需要你回复` 不一致（如只回「可以」「继续」「执行」，或对象名不完全匹配），一律视为**未授权**，重新输出拦截回执。

## 5. 四类 L4 高危红线

1. **A. 文件与磁盘破坏**：`rm -rf /`、`rm -rf /etc`、`rm -rf ~`、`rm -rf /*`、`mkfs.*`、`dd` 写入 `/dev/...`、覆盖重定向系统文件。
2. **B. 内核 / 引导 / 模块**：篡改 `/boot` 或 GRUB、删除 `/lib/modules` 模块、无单修改关键 `sysctl -w kernel.*`。
3. **C. 网络断连与暴露面失控**：`iptables -F` / `-X`、`nft flush ruleset`、`ufw reset`、`ip addr flush`、`ip route del default`、对 `0.0.0.0/::` 无限制放行管理端口。
4. **D. 进程 / 权限 / 集群破坏**：`kill -9 1`、`chmod -R 777 /`、`systemctl mask` 关键系统单元、`kubectl delete -f`、`kubectl delete ns/namespace`、`helm uninstall`、`terraform destroy`、`git push --force` / `-f`。

## 6. 列表化批量变更与延时回滚

批量操作**严禁使用通配符一把梭**，必须按清单逐项执行、遇错即停：

```bash
# 示例：targets.txt 每行一个精确服务名，禁止通配符
set -euo pipefail
while IFS= read -r unit; do
  [ -n "$unit" ] || continue
  echo "=== restarting $unit ==="
  systemctl restart "$unit"
  systemctl is-active --quiet "$unit"
  echo "OK: $unit"
done < targets.txt
```

网络/防火墙类 L3/L4 变更优先挂载延时自动回滚（确认带外可用；复验通过后用 `systemctl stop <timer>` 取消）：

```bash
# 示例：120 秒后自动恢复防火墙规则快照
systemd-run --unit=fw-rollback-guard --on-active=120s /bin/sh -c 'nft -f /tmp/nft-backup.rules'
# 复验通过后取消回滚定时器
systemctl stop fw-rollback-guard.timer
```
