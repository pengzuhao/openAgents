#!/usr/bin/env python3
"""Audit CLI for open-ops verifiable Markdown incident/change reports.

Standard library only. Exit codes:
  0 - Report passes all structural and evidence integrity audits
  1 - Missing file or invalid CLI usage
  2 - One or more audit issues detected
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_SECTIONS: tuple[str, ...] = (
    "概述",
    "时间线",
    "证据",
    "根因",
    "处置与验证",
    "遗留风险",
    "复盘",
)

EVIDENCE_ID_RE = re.compile(r"\bE([1-9][0-9]*)\b")
CHANGE_ID_RE = re.compile(r"\b(?:CHG|CR|TICKET|ORDER)-[A-Za-z0-9_-]+\b", re.IGNORECASE)
EXEC_LEVEL_RE = re.compile(r"\bL([234])\b")


def _split_top_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into level-2 (##) sections preserving heading text."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading = "__preamble__"
    current_body: list[str] = []

    in_fence = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            current_body.append(line)
            continue
        if not in_fence and re.match(r"^##\s+", line):
            sections.append((current_heading, current_body))
            current_heading = re.sub(r"^##\s+", "", line).strip()
            current_body = []
        else:
            current_body.append(line)
    sections.append((current_heading, current_body))
    return [(h, "\n".join(b)) for h, b in sections]


def _find_section(sections: list[tuple[str, str]], keyword: str) -> tuple[str, str] | None:
    for heading, body in sections:
        if heading != "__preamble__" and keyword in heading:
            return heading, body
    return None


def _extract_defined_evidence(evidence_body: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    # Accept ### E1, **E1**, - E1:, | E1 |, or line-start E1:/E1： definitions
    patterns = (
        re.compile(r"^#{3,6}\s+(E[1-9][0-9]*)\b"),
        re.compile(r"^\*\*(E[1-9][0-9]*)\*\*\s*[:：]?"),
        re.compile(r"^[-*]\s+(E[1-9][0-9]*)\s*[:：]"),
        re.compile(r"^\|\s*(E[1-9][0-9]*)\s*\|"),
        re.compile(r"^(E[1-9][0-9]*)\s*[:：]"),
    )
    in_fence = False
    for line in evidence_body.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for pat in patterns:
            m = pat.match(s)
            if m:
                eid = m.group(1)
                if eid not in seen:
                    seen.add(eid)
                    found.append(eid)
                break
    return found


def _has_valid_hypothesis_table(text: str) -> bool:
    lines = text.splitlines()
    in_fence = False
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("```"):
            in_fence = not in_fence
            i += 1
            continue
        if not in_fence and "|" in s and "反证条件" in s and "最小验证命令" in s:
            # Verify separator line and at least one non-empty data row follow.
            if i + 2 < len(lines):
                sep = lines[i + 1].strip()
                if "|" in sep and re.search(r"-{2,}", sep):
                    j = i + 2
                    while j < len(lines) and "|" in lines[j]:
                        cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                        if any(cells):
                            return True
                        j += 1
        i += 1
    return False


def _strip_fenced_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def audit_report(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    sections = _split_top_sections(text)
    issues: list[dict[str, str]] = []

    # 1. Required 7 sections
    for req in REQUIRED_SECTIONS:
        if _find_section(sections, req) is None:
            issues.append(
                {
                    "code": "MISSING_SECTION",
                    "detail": f"缺少必需章节（## 标题需包含）：{req}",
                }
            )

    # 2. Evidence definitions and citation closure
    ev_sec = _find_section(sections, "证据")
    defined_ids: list[str] = []
    if ev_sec is not None:
        defined_ids = _extract_defined_evidence(ev_sec[1])
    if not defined_ids:
        issues.append(
            {
                "code": "NO_EVIDENCE_DEFINED",
                "detail": "§证据 章节中未定义任何证据编号（例如 `### E1：...`）",
            }
        )

    cited_set: set[str] = set()
    for heading, body in sections:
        if heading != "__preamble__" and "证据" in heading:
            continue
        clean_body = _strip_fenced_code(body)
        for m in EVIDENCE_ID_RE.finditer(clean_body):
            cited_set.add(f"E{m.group(1)}")

    cited_ids = sorted(cited_set, key=lambda x: int(x[1:]))
    dangling = [eid for eid in cited_ids if eid not in set(defined_ids)]
    if dangling:
        issues.append(
            {
                "code": "DANGLING_EVIDENCE_REF",
                "detail": f"正文引用了 §证据 中不存在的证据编号：{dangling}",
            }
        )

    # 3. Speculative claim -> mandatory hypothesis falsification table
    non_code = _strip_fenced_code(text)
    if any(tok in non_code for tok in ("最可能", "推测", "假设")):
        if not _has_valid_hypothesis_table(text):
            issues.append(
                {
                    "code": "MISSING_HYPOTHESIS_TABLE",
                    "detail": "报告包含「最可能/推测/假设」，但缺少含「反证条件」与「最小验证命令」列且至少 1 条数据行的假设证伪表",
                }
            )

    # 4. L2/L3/L4 change authorization & exposure audit
    action_sec = _find_section(sections, "处置与验证")
    action_body = _strip_fenced_code(action_sec[1]) if action_sec else ""
    if EXEC_LEVEL_RE.search(action_body) or ("变更单" in action_body and re.search(r"L[234]", non_code)):
        auth_match = re.search(r"授权依据\s*[:：]\s*(.+)", action_body)
        if not auth_match:
            issues.append(
                {
                    "code": "MISSING_AUTH_BASIS",
                    "detail": "涉及 L2–L4 变更，但 §处置与验证 缺少「授权依据：」行",
                }
            )
        else:
            auth_val = auth_match.group(1).strip()
            has_ticket = CHANGE_ID_RE.search(auth_val) is not None
            has_quote_or_detail = any(ch in auth_val for ch in ('"', "“", "”", "'", "「", "『"))
            is_bare_confirm = auth_val in ("已获用户确认", "用户已确认", "已确认", "已授权")
            if is_bare_confirm or not has_ticket or not has_quote_or_detail:
                issues.append(
                    {
                        "code": "WEAK_AUTH_BASIS",
                        "detail": "L2–L4 授权依据必须包含变更单编号（如 CHG-YYYYMMDD-1）和引号内的用户授权原文，禁止只写「已获用户确认」",
                    }
                )
        if not re.search(r"验证结果\s*[:：]", action_body):
            issues.append(
                {
                    "code": "MISSING_VERIFY_RESULT",
                    "detail": "涉及 L2–L4 变更，但 §处置与验证 缺少「验证结果：」实际输出记录",
                }
            )
        if "暴露面变化" not in non_code:
            issues.append(
                {
                    "code": "MISSING_EXPOSURE_DIFF",
                    "detail": "涉及 L2–L4 变更，但报告缺少「暴露面变化」改前改后对照",
                }
            )

    # 5. Blind-spot & evidence timestamp honesty
    if "未验证" not in non_code:
        issues.append(
            {
                "code": "MISSING_BLIND_SPOT",
                "detail": "报告缺少显式「未验证」/盲区声明（无盲区亦须写明范围边界）",
            }
        )
    if "取证时间点" not in non_code:
        issues.append(
            {
                "code": "MISSING_EVIDENCE_TIMESTAMP",
                "detail": "报告末尾缺少「取证时间点」（含时区）",
            }
        )

    return {
        "ok": len(issues) == 0,
        "file": str(path),
        "evidenceDefined": defined_ids,
        "evidenceCited": cited_ids,
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="report_audit.py",
        description="Audit an open-ops Markdown incident/change report for structural & evidence integrity.",
    )
    parser.add_argument("report", help="Path to the Markdown report file")
    args = parser.parse_args(argv)

    path = Path(args.report)
    if not path.is_file():
        print(json.dumps({"ok": False, "error": f"file not found: {path}"}, ensure_ascii=False))
        return 1

    result = audit_report(path)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
