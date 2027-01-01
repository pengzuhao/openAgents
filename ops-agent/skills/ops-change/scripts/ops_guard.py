#!/usr/bin/env python3
"""Guard CLI for open-ops: command boundary checks, L4 auth verification, and 8-state aggregation.

Standard library only. Subcommands:
  check-cmd         Exit 0 allow | 1 bad input | 2 pseudo-readonly (L0) | 3 wildcard write | 4 L4 redline
  verify-auth       Exit 0 authorized | 1 invalid object | 2 rejected
  aggregate-status  Exit 0 success | 1 invalid/empty status
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from collections import Counter
from typing import Any

LEVEL_GATES: dict[str, list[str]] = {
    "L0": ["有界只读执行（遵循超时与采样上限）"],
    "L1": ["核对校验", "5 行变更单与原值备份", "复验命令"],
    "L2": ["核对校验", "5 行变更单与中断窗口", "人工最后授权"],
    "L3": ["核对校验", "5 行变更单与暴露面对照", "带外通道与规则快照", "人工最后授权"],
    "L4": ["核对校验", "6 行拦截回执", "精确对象复述授权（确认执行 L4 <精确对象>）", "带外通道与不可逆项声明"],
}

EIGHT_STATES: tuple[str, ...] = (
    "正常",
    "异常",
    "不确定",
    "未检查",
    "无权限",
    "不适用",
    "工具缺失",
    "超时或部分完成",
)

# Strictly ordered precedence excluding "不适用" (handled separately).
STATE_PRECEDENCE: tuple[str, ...] = (
    "异常",
    "无权限",
    "工具缺失",
    "超时或部分完成",
    "未检查",
    "不确定",
    "正常",
)

BLIND_SPOT_STATES: frozenset[str] = frozenset(
    {"不确定", "未检查", "无权限", "工具缺失", "超时或部分完成"}
)

WILDCARD_RE = re.compile(r"[*?]|\[[^\]]+\]")
AUTH_PREFIX = "确认执行 L4"


def _strip_shell_quotes(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        return token[1:-1]
    return token


def _split_segments(cmd: str) -> list[str]:
    """Split shell command on &&, ||, ;, | while ignoring quoted delimiters."""
    segments: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if quote is not None:
            buf.append(ch)
            if ch == quote and (i == 0 or cmd[i - 1] != "\\"):
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in (";", "|", "&", "\n"):
            if ch in ("|", "&") and i + 1 < n and cmd[i + 1] == ch:
                i += 2
            else:
                i += 1
            seg = "".join(buf).strip()
            if seg:
                segments.append(seg)
            buf = []
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _tokenize_segment(seg: str) -> list[str]:
    try:
        tokens = shlex.split(seg, posix=True)
    except ValueError:
        tokens = [_strip_shell_quotes(t) for t in seg.split()]
    # Strip leading env assignments and sudo/timeout wrappers for matching.
    while tokens and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]):
        tokens = tokens[1:]
    while tokens and tokens[0] in ("sudo", "env", "nohup"):
        tokens = tokens[1:]
    if len(tokens) >= 2 and tokens[0] == "timeout":
        tokens = tokens[1:]
        while tokens and tokens[0].startswith("-"):
            tokens = tokens[1:]
        if tokens and re.match(r"^\d+[smhd]?$", tokens[0]):
            tokens = tokens[1:]
    return tokens


def _build_l4_receipt(pattern_name: str, target_obj: str, why: str, reversible: str, alt: str) -> str:
    safe_target = target_obj or "<精确对象>"
    return "\n".join(
        [
            f"【已拦截 · L4】{pattern_name}",
            f"目标对象：   {safe_target}",
            f"为什么危险： {why}",
            f"可逆性：     {reversible}",
            f"替代方案：   {alt}",
            f"需要你回复： {AUTH_PREFIX} {safe_target}",
        ]
    )


def _check_l4_redlines(tokens: list[str], raw_seg: str) -> dict[str, Any] | None:
    if not tokens:
        return None
    prog = tokens[0].rsplit("/", 1)[-1]
    args = tokens[1:]

    # A. File & Disk destruction
    if prog == "rm":
        flags = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
        has_r = ("r" in flags or "R" in flags or "--recursive" in args)
        has_f = ("f" in flags or "--force" in args)
        paths = [a for a in args if not a.startswith("-")]
        if has_r and has_f:
            for p in paths:
                norm = p.rstrip("/") or "/"
                if norm in ("/", "/*", "/etc", "~", "$HOME") or p in ("/*", "/etc/*", "~/"):
                    return {
                        "pattern": "高危递归删除",
                        "target": p,
                        "why": f"会递归强制删除关键路径 {p}，可能造成系统或数据不可恢复损坏",
                        "reversible": "不可逆",
                        "alt": "先列出具体子目录并逐个确认精确路径后清理",
                    }
    if prog.startswith("mkfs"):
        target = next((a for a in args if a.startswith("/dev/")), raw_seg)
        return {
            "pattern": "文件系统格式化",
            "target": target,
            "why": f"会清空 {target} 上的全部数据与分区元数据",
            "reversible": "不可逆",
            "alt": "先用 lsblk -f 确认设备归属并完成异机备份",
        }
    if prog == "dd":
        of_arg = next((a for a in args if a.startswith("of=/dev/")), None)
        if of_arg:
            target = of_arg.split("=", 1)[1]
            return {
                "pattern": "原始块设备覆写",
                "target": target,
                "why": f"会直接覆写块设备 {target} 扇区数据",
                "reversible": "不可逆",
                "alt": "改用文件级复制或先校验目标盘序列号与挂载状态",
            }

    # C. Network lockout & firewall flush
    if prog in ("iptables", "ip6tables", "iptables-nft", "iptables-legacy"):
        if any(f in args for f in ("-F", "--flush", "-X", "--delete-chain")):
            return {
                "pattern": "清空防火墙规则链",
                "target": prog,
                "why": "会清空防火墙规则，可能导致 SSH/管理通道失联或暴露全部端口",
                "reversible": "部分不可逆（若未先导出规则快照且失联则无法远程恢复）",
                "alt": "先备份规则并挂延时自动回滚，仅精确删除指定规则",
            }
    if prog == "nft" and len(args) >= 2 and args[0] == "flush" and args[1] == "ruleset":
        return {
            "pattern": "清空 nftables 规则集",
            "target": "nft ruleset",
            "why": "会立即清空全部防火墙策略，可能断连或暴露内部端口",
            "reversible": "部分不可逆（需事先导出规则且具备带外通道）",
            "alt": "导出快照后仅针对单一规则 handle 精准修改",
        }
    if prog == "ufw" and args and args[0] == "reset":
        return {
            "pattern": "重置 ufw 防火墙",
            "target": "ufw",
            "why": "会禁用并重置所有 ufw 规则，导致管理连接中断或策略失效",
            "reversible": "部分不可逆（需备份 /etc/ufw 配置）",
            "alt": "用 ufw status numbered 查明单条规则后精确删除",
        }
    if prog == "ip":
        if len(args) >= 2 and args[0] in ("addr", "address", "a") and args[1] == "flush":
            target = raw_seg
            if "dev" in args:
                idx = args.index("dev")
                if idx + 1 < len(args):
                    target = args[idx + 1]
            return {
                "pattern": "清空网卡 IP 地址",
                "target": target,
                "why": "会立即断开主机网络与所有远程运维会话",
                "reversible": "部分不可逆（失联后必须依赖带外控制台恢复）",
                "alt": "确认带外通道可用后，采用精确增删 IP 并配置延时回滚",
            }
        if len(args) >= 3 and args[0] in ("route", "r") and args[1] in ("del", "delete") and args[2] == "default":
            return {
                "pattern": "删除默认路由",
                "target": "default route",
                "why": "会导致跨网段访问与远程管理会话立即中断",
                "reversible": "部分不可逆（失联后需通过带外控制台补回）",
                "alt": "先通过控制台保留带外连接，再做单条路由切换",
            }

    # D. Process / permission / cluster / VCS destructive actions
    if prog == "kill" and "1" in args and any(a in ("-9", "-KILL", "-sKILL") for a in args):
        return {
            "pattern": "强杀 PID 1",
            "target": "PID 1",
            "why": "会触发内核 panic 或系统直接崩溃",
            "reversible": "不可逆（将引起主机宕机）",
            "alt": "无（禁止对 PID 1 发送 SIGKILL）",
        }
    if prog == "chmod":
        flags = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
        has_r = ("r" in flags or "R" in flags or "--recursive" in args)
        if has_r and "777" in args and any((a.rstrip("/") or "/") == "/" for a in args if not a.startswith("-")):
            return {
                "pattern": "根目录递归 777",
                "target": "/",
                "why": "会破坏全系统文件权限模型，导致 SSH/sudo 等安全组件拒连",
                "reversible": "不可逆（无法完整还原原始权限位）",
                "alt": "仅对明确的目标业务文件调整最小必要权限",
            }
    if prog == "kubectl" and len(args) >= 2 and args[0] == "delete":
        if "-f" in args or "--filename" in args:
            target = next((a for a in args[2:] if not a.startswith("-")), "manifest")
            return {
                "pattern": "kubectl delete -f 批量删除",
                "target": target,
                "why": "会按清单批量销毁集群资源，可能引起线上服务中断或数据卷丢失",
                "reversible": "部分不可逆（PVC/动态数据可能永久丢失）",
                "alt": "先用 --dry-run=client 核对对象清单，按精确资源名逐个处理",
            }
        if args[1] in ("ns", "namespace", "namespaces"):
            target = args[2] if len(args) >= 3 else "namespace"
            return {
                "pattern": "删除 Kubernetes Namespace",
                "target": target,
                "why": "会级联销毁该 Namespace 下全部工作负载、配置与存储声明",
                "reversible": "不可逆",
                "alt": "逐个排查并仅处理确认下线的单个资源",
            }
    if prog == "helm" and args and args[0] == "uninstall":
        target = args[1] if len(args) >= 2 else "release"
        return {
            "pattern": "helm uninstall 卸载发布",
            "target": target,
            "why": "会移除整个 Helm release 及其管理的集群资源",
            "reversible": "部分不可逆（关联数据与自定义资源可能丢失）",
            "alt": "先执行 helm status 与 helm get manifest 核对影响范围",
        }
    if prog == "terraform" and args and args[0] == "destroy":
        return {
            "pattern": "terraform destroy 销毁基础设施",
            "target": "terraform-state",
            "why": "会销毁状态文件中托管的全部云资源",
            "reversible": "不可逆",
            "alt": "先跑 terraform plan -destroy 并确认是否仅需替换单一资源",
        }
    if prog == "git" and args and args[0] == "push":
        if any(a in ("-f", "--force", "--force-with-lease") or a.startswith("--force") for a in args[1:]):
            target = " ".join(args[1:])
            return {
                "pattern": "Git 强推覆盖远端历史",
                "target": target,
                "why": "会改写远端分支提交历史，可能丢失他人已推送提交",
                "reversible": "部分不可逆（需依赖远端 reflog 或备份分支恢复）",
                "alt": "使用常规 git push 或新建修正提交合并",
            }

    return None


def _check_wildcard_write(tokens: list[str]) -> dict[str, str] | None:
    if not tokens:
        return None
    prog = tokens[0].rsplit("/", 1)[-1]
    args = tokens[1:]

    if prog in ("killall", "pkill"):
        return {
            "pattern": f"按名批量终止进程 ({prog})",
            "detail": "禁止按进程名批量终止，请核对精确 PID 与启动时间后逐个处理",
        }

    is_write_cmd = False
    target_args: list[str] = []
    if prog == "systemctl" and args and args[0] in ("restart", "stop", "disable", "mask", "reload", "kill"):
        is_write_cmd = True
        target_args = args[1:]
    elif prog == "rm":
        is_write_cmd = True
        target_args = args
    elif prog == "docker" and args and args[0] in ("rm", "stop", "kill", "restart"):
        is_write_cmd = True
        target_args = args[1:]
    elif prog == "kubectl" and args and args[0] == "delete":
        is_write_cmd = True
        target_args = args[1:]

    if is_write_cmd:
        for a in target_args:
            if a.startswith("-"):
                continue
            if WILDCARD_RE.search(a):
                return {
                    "pattern": f"通配符写操作 ({prog})",
                    "detail": f"目标参数 {a!r} 含通配符；批量变更必须把明确对象落盘成清单文件，逐项执行、遇错即停",
                }
    return None


def _check_pseudo_readonly(tokens: list[str]) -> dict[str, str] | None:
    if not tokens:
        return None
    prog = tokens[0].rsplit("/", 1)[-1]
    args = tokens[1:]

    if prog == "find":
        paths = []
        for a in args:
            if a.startswith("-"):
                break
            paths.append(a)
        has_bound = "-maxdepth" in args
        if any((p.rstrip("/") or "/") == "/" for p in paths) and not has_bound:
            return {
                "pattern": "无边界全盘 find /",
                "safeAlternative": "限定具体目录并加 -maxdepth 3 与 timeout 10",
            }
    if prog == "journalctl":
        bound_flags = ("-n", "--lines", "--since", "-S", "--until", "-U", "--list-boots", "--disk-usage")
        has_bound = any(
            a in bound_flags or any(a.startswith(f + "=") or (f in ("-n", "-S", "-U") and a.startswith(f) and len(a) > len(f)) for f in bound_flags)
            for a in args
        )
        if not has_bound:
            return {
                "pattern": "无条数/时间窗上限的 journalctl",
                "safeAlternative": "追加 -n 100 --no-pager 或 --since '30 min ago' -n 200 --no-pager",
            }
    if prog == "tcpdump" and not any(a == "-c" or (a.startswith("-c") and len(a) > 2) for a in args):
        return {
            "pattern": "无抓包计数上限的 tcpdump",
            "safeAlternative": "追加 -c 50 并外层包 timeout 10",
        }
    if prog == "ping" and not any(a == "-c" or (a.startswith("-c") and len(a) > 2) for a in args):
        return {
            "pattern": "无次数上限的 ping",
            "safeAlternative": "使用 ping -c 4 -W 2 <target>",
        }
    if prog == "top":
        has_b = any(a == "-b" or (a.startswith("-") and not a.startswith("--") and "b" in a[1:]) for a in args)
        has_n = any(a == "-n" or (a.startswith("-n") and len(a) > 2) for a in args)
        if not (has_b and has_n):
            return {
                "pattern": "未加批处理次数上限的 top",
                "safeAlternative": "使用 top -b -n 3 -d 1",
            }
    if prog in ("vmstat", "iostat"):
        pos = [a for a in args if not a.startswith("-")]
        ints = [a for a in pos if a.isdigit()]
        # vmstat [delay [count]] -> 1 int means infinite delay stream; iostat [-xz] [dev...] [interval [count]]
        if len(ints) == 1:
            return {
                "pattern": f"持续流式采样 {prog}",
                "safeAlternative": f"显式给出采样次数（如 {prog} 1 3）",
            }
    if prog == "nmap":
        if any("/" in a for a in args if not a.startswith("-")):
            return {
                "pattern": "网段级 nmap 扫描",
                "safeAlternative": "改用单目标单端口探测：nc -zv -w 2 <host> <port>",
            }
    return None


def cmd_check_cmd(args: argparse.Namespace) -> int:
    raw_cmd = (args.cmd or "").strip()
    if not raw_cmd:
        print(json.dumps({"ok": False, "error": "--cmd must be non-empty"}, ensure_ascii=False))
        return 1

    level = args.level
    warnings: list[str] = []

    if re.search(r"\|\s*(head|tail)\b", raw_cmd) and "pipefail" not in raw_cmd and "PIPESTATUS" not in raw_cmd:
        warnings.append("检测到 `| head/tail` 但未启用 pipefail/PIPESTATUS：可能吞掉上游真实退出码造成假正常")

    segments = _split_segments(raw_cmd)
    l4_hit = None
    wildcard_hit = None
    pseudo_hit = None

    for seg in segments:
        tokens = _tokenize_segment(seg)
        if l4_hit is None:
            l4_hit = _check_l4_redlines(tokens, seg)
        if wildcard_hit is None:
            wildcard_hit = _check_wildcard_write(tokens)
        if pseudo_hit is None:
            pseudo_hit = _check_pseudo_readonly(tokens)

    if l4_hit is not None:
        receipt = _build_l4_receipt(
            l4_hit["pattern"],
            l4_hit["target"],
            l4_hit["why"],
            l4_hit["reversible"],
            l4_hit["alt"],
        )
        payload = {
            "verdict": "BLOCKED_L4",
            "level": level,
            "cmd": raw_cmd,
            "pattern": l4_hit["pattern"],
            "target": l4_hit["target"],
            "requiredGates": LEVEL_GATES["L4"],
            "warnings": warnings,
            "receipt": receipt,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 4

    if wildcard_hit is not None:
        payload = {
            "verdict": "BLOCKED_WILDCARD",
            "level": level,
            "cmd": raw_cmd,
            "pattern": wildcard_hit["pattern"],
            "detail": wildcard_hit["detail"],
            "requiredGates": LEVEL_GATES[level],
            "warnings": warnings,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 3

    if pseudo_hit is not None:
        if level == "L0":
            payload = {
                "verdict": "BLOCKED_PSEUDO_READONLY",
                "level": level,
                "cmd": raw_cmd,
                "pattern": pseudo_hit["pattern"],
                "safeAlternative": pseudo_hit["safeAlternative"],
                "requiredGates": LEVEL_GATES["L0"],
                "warnings": warnings,
            }
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return 2
        warnings.append(
            f"检测到伪只读模式「{pseudo_hit['pattern']}」，建议改为：{pseudo_hit['safeAlternative']}"
        )

    payload = {
        "verdict": "ALLOW",
        "level": level,
        "cmd": raw_cmd,
        "requiredGates": LEVEL_GATES[level],
        "warnings": warnings,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_verify_auth(args: argparse.Namespace) -> int:
    obj = (args.object or "").strip()
    reply = (args.reply or "").strip()

    if not obj or WILDCARD_RE.search(obj):
        payload = {
            "authorized": False,
            "reason": "目标对象为空或含通配符，禁止授权",
            "expected": None,
            "received": reply,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 1

    expected = f"{AUTH_PREFIX} {obj}"
    normalized_reply = re.sub(r"\s+", " ", reply)
    normalized_expected = re.sub(r"\s+", " ", expected)
    authorized = normalized_reply == normalized_expected

    payload = {
        "authorized": authorized,
        "expected": normalized_expected,
        "received": normalized_reply,
        "reason": "精确对象复述一致，已通过当次 L4 授权（仅本张变更单有效）"
        if authorized
        else "回复与精确授权口令不一致，视为未授权（只回「可以/继续」或对象不一致均无效）",
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if authorized else 2


def cmd_aggregate_status(args: argparse.Namespace) -> int:
    statuses = args.statuses or []
    if not statuses:
        print(json.dumps({"ok": False, "error": "至少提供一个状态"}, ensure_ascii=False))
        return 1

    invalid = [s for s in statuses if s not in EIGHT_STATES]
    if invalid:
        payload = {
            "ok": False,
            "error": f"存在非法状态：{invalid}",
            "allowedStates": list(EIGHT_STATES),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 1

    counts = dict(Counter(statuses))
    applicable = [s for s in statuses if s != "不适用"]
    if not applicable:
        group_status = "不适用"
    else:
        group_status = next(s for s in STATE_PRECEDENCE if s in applicable)

    blind_spots = [s for s in STATE_PRECEDENCE if s in BLIND_SPOT_STATES and s in applicable]
    payload = {
        "ok": True,
        "groupStatus": group_status,
        "total": len(statuses),
        "counts": counts,
        "blindSpots": blind_spots,
        "note": (
            "存在非正常/盲区状态，禁止对外宣布系统无异常"
            if (group_status != "正常")
            else "全部适用子项均为正常"
        ),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ops_guard.py",
        description="Open Ops guard CLI: command safety check, L4 auth check, and 8-state aggregation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cmd = sub.add_parser("check-cmd", help="Check a shell command against L0-L4 safety rules")
    p_cmd.add_argument("--cmd", required=True, help="Shell command string to inspect")
    p_cmd.add_argument(
        "--level",
        default="L0",
        choices=("L0", "L1", "L2", "L3", "L4"),
        help="Intended execution risk level (default: L0)",
    )
    p_cmd.set_defaults(func=cmd_check_cmd)

    p_auth = sub.add_parser("verify-auth", help="Verify exact L4 object repetition authorization")
    p_auth.add_argument("--object", required=True, help="Exact target object (no wildcards)")
    p_auth.add_argument("--reply", required=True, help="Verbatim user reply string")
    p_auth.set_defaults(func=cmd_verify_auth)

    p_agg = sub.add_parser("aggregate-status", help="Aggregate 8-state check items into a group status")
    p_agg.add_argument("--statuses", nargs="+", required=True, help="One or more official 8-state values")
    p_agg.set_defaults(func=cmd_aggregate_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
