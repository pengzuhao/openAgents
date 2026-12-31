#!/usr/bin/env python3
"""Check Chinese shot dialogues for high-risk polyphones and max length.

Standard-library only. Outputs JSON to stdout.
Exit codes:
  0 - clean (no issues found)
  2 - one or more dialogue issues found
  1 - usage or input parsing error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Curated high-risk Chinese polyphones frequently misread by TTS/voice models.
# Mapping: character -> (readings, rewrite guidance)
HIGH_RISK_POLYPHONES: dict[str, tuple[str, str]] = {
    "重": ("zhòng / chóng", "Distinguish weight vs. repeat; e.g. rewrite 重新 as 再次."),
    "行": ("xíng / háng", "Distinguish walk/ok vs. row/bank; clarify context or pinyin lock."),
    "长": ("cháng / zhǎng", "Distinguish long vs. grow/elder; rewrite or lock reading."),
    "还": ("hái / huán", "Distinguish still vs. return; rewrite 归还/还有 explicitly."),
    "得": ("de / dé / děi", "Particle/obtain/must; replace 必须 for děi when ambiguous."),
    "着": ("zhe / zháo / zhuó", "Verify aspect vs. catch vs. wear; rewrite if short line."),
    "乐": ("lè / yuè", "Distinguish happy vs. music; use 快乐/音乐 or lock reading."),
    "数": ("shù / shǔ", "Distinguish number vs. count; clarify context or pinyin lock."),
    "差": ("chà / chā / chāi", "Distinguish bad/diff/errand; rewrite when unambiguous option exists."),
    "朝": ("cháo / zhāo", "Distinguish toward/dynasty vs. morning; rewrite 早晨/面向."),
    "降": ("jiàng / xiáng", "Distinguish fall vs. surrender; rewrite 下降/投降 explicitly."),
    "传": ("chuán / zhuàn", "Distinguish pass/spread vs. biography; lock reading if noun."),
    "调": ("tiáo / diào", "Distinguish adjust vs. transfer/tone; lock reading."),
    "量": ("liàng / liáng", "Distinguish quantity vs. measure; clarify context."),
    "弹": ("tán / dàn", "Distinguish pluck/bounce vs. bullet/bomb; rewrite if short."),
    "泊": ("bó / pō", "Distinguish moor vs. lake; lock reading in proper nouns."),
    "藏": ("cáng / zàng", "Distinguish hide vs. storage/region; rewrite 躲藏/隐藏 if needed."),
    "系": ("xì / jì", "Distinguish system/department vs. tie; rewrite 捆住/绑好 for jì."),
    "觉": ("jué / jiào", "Distinguish feel vs. sleep; lock reading when standalone."),
    "应": ("yīng / yìng", "Distinguish should vs. respond; rewrite 应该/回应."),
    "模": ("mó / mú", "Distinguish model vs. mold/appearance; rewrite 样子 for mú."),
    "血": ("xuè / xiě", "Literary vs. colloquial blood; lock consistent reading."),
    "露": ("lù / lòu", "Distinguish dew/expose vs. reveal colloquially; lock reading."),
    "曾": ("céng / zēng", "Distinguish once vs. surname/great-; rewrite 曾经 if needed."),
    "空": ("kōng / kòng", "Distinguish empty/sky vs. spare time/gap; clarify context."),
    "当": ("dāng / dàng", "Distinguish serve/when vs. treat as/pawn; rewrite 作为/此刻."),
    "更": ("gèng / gēng", "Distinguish more vs. replace/night watch; lock reading."),
    "度": ("dù / duó", "Distinguish degree vs. estimate; lock reading."),
    "处": ("chǔ / chù", "Distinguish handle vs. place; rewrite 地方/处理."),
    "盛": ("shèng / chéng", "Distinguish flourishing vs. ladle/hold; rewrite 装满 for chéng."),
    "角": ("jiǎo / jué", "Distinguish corner/horn vs. role; rewrite 演员/角色 explicitly."),
    "干": ("gān / gàn", "Distinguish dry vs. do/trunk; rewrite 做/干燥 if ambiguous."),
    "校": ("jiào / xiào", "Distinguish calibrate/proofread (jiào, e.g. 校准/校对) vs. school (xiào); rewrite 核对/校准 if ambiguous."),
    "为": ("wéi / wèi", "Distinguish act as/become vs. for; clarify context."),
    "落": ("luò / là / lào", "Distinguish fall vs. leave behind/colloquial; rewrite 掉落/遗漏."),
    "背": ("bèi / bēi", "Distinguish back/recite vs. carry on back; clarify context."),
    "散": ("sàn / sǎn", "Distinguish disperse vs. loose; rewrite 散开/松散."),
    "卷": ("juǎn / juàn", "Distinguish roll up vs. scroll/exam paper; clarify context."),
    "舍": ("shě / shè", "Distinguish give up vs. house/dorm; rewrite 放弃/宿舍."),
    "载": ("zài / zǎi", "Distinguish carry/load vs. record/year; clarify context."),
    "供": ("gōng / gòng", "Distinguish supply vs. confess/offering; clarify context."),
    "削": ("xuē / xiāo", "Literary vs. peel/pare; rewrite 削减/刮去 if ambiguous."),
    "塞": ("sāi / sè / sài", "Distinguish stuff vs. block vs. frontier pass; rewrite 堵住/塞进."),
}

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
ASCII_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?")
PREFIX_RE = re.compile(r"^\s*([A-Za-z0-9_-]{1,24})\s*[:|]\s*(.+?)\s*$")


def count_spoken_chars(text: str) -> int:
    """Count CJK characters plus ASCII alphanumeric words (ignoring punctuation/spaces)."""
    cjk_count = len(CJK_RE.findall(text))
    ascii_words = len(ASCII_WORD_RE.findall(text))
    return cjk_count + ascii_words


def extract_dialogue_text(item: dict[str, Any]) -> str:
    for key in ("dialogue", "line", "text", "zh"):
        val = item.get(key)
        if isinstance(val, str):
            return val.strip()
    return ""


def parse_json_payload(raw: str) -> list[tuple[str, str]]:
    data = json.loads(raw)
    entries: list[tuple[str, str]] = []

    def handle_list(items: list[Any], prefix: str = "") -> None:
        for idx, item in enumerate(items, start=1):
            if isinstance(item, str):
                entries.append((f"{prefix}L{idx:03d}", item.strip()))
            elif isinstance(item, dict):
                shot_id = str(item.get("id") or item.get("shot_id") or f"{prefix}S{idx:03d}")
                text = extract_dialogue_text(item)
                if text:
                    entries.append((shot_id, text))

    if isinstance(data, list):
        handle_list(data)
    elif isinstance(data, dict):
        if isinstance(data.get("episodes"), list):
            for ep_idx, ep in enumerate(data["episodes"], start=1):
                if isinstance(ep, dict):
                    ep_id = str(ep.get("episode") or ep.get("id") or f"EP{ep_idx:02d}")
                    shots = ep.get("shots") or ep.get("lines") or ep.get("segments") or []
                    if isinstance(shots, list):
                        handle_list(shots, prefix=f"{ep_id}_")
        elif any(isinstance(data.get(k), list) for k in ("shots", "lines", "segments")):
            for key in ("shots", "lines", "segments"):
                if isinstance(data.get(key), list):
                    handle_list(data[key])
                    break
        else:
            shot_id = str(data.get("id") or data.get("shot_id") or "S001")
            text = extract_dialogue_text(data)
            if text:
                entries.append((shot_id, text))
    else:
        raise ValueError("Unsupported JSON root type; expected object or array.")

    return entries


def parse_text_payload(raw: str) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    idx = 0
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        idx += 1
        match = PREFIX_RE.match(stripped)
        if match:
            entries.append((match.group(1), match.group(2).strip()))
        else:
            entries.append((f"L{idx:03d}", stripped))
    return entries


def load_entries(path: str | None, use_stdin: bool, fmt: str) -> list[tuple[str, str]]:
    if use_stdin:
        raw = sys.stdin.read()
        source_hint = ""
    elif path:
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Input file not found: {path}")
        raw = file_path.read_text(encoding="utf-8")
        source_hint = file_path.suffix.lower()
    else:
        raise ValueError("Provide either an input file path or --stdin.")

    selected = fmt
    if selected == "auto":
        stripped = raw.lstrip()
        if source_hint == ".json" or stripped.startswith(("{", "[")):
            selected = "json"
        else:
            selected = "text"

    if selected == "json":
        return parse_json_payload(raw)
    return parse_text_payload(raw)


def check_entries(
    entries: list[tuple[str, str]],
    max_chars: int,
    allow_chars: set[str],
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    flagged_ids: set[str] = set()
    too_long_count = 0
    polyphone_count = 0

    for shot_id, text in entries:
        spoken_chars = count_spoken_chars(text)
        if spoken_chars > max_chars:
            too_long_count += 1
            flagged_ids.add(shot_id)
            issues.append(
                {
                    "id": shot_id,
                    "type": "too_long",
                    "dialogue": text,
                    "spoken_chars": spoken_chars,
                    "max_chars": max_chars,
                    "suggestion": f"Split or tighten dialogue to <= {max_chars} spoken chars.",
                }
            )

        char_positions: dict[str, list[int]] = {}
        for pos, ch in enumerate(text):
            if ch in HIGH_RISK_POLYPHONES and ch not in allow_chars:
                char_positions.setdefault(ch, []).append(pos)

        for ch, positions in char_positions.items():
            readings, guide = HIGH_RISK_POLYPHONES[ch]
            polyphone_count += 1
            flagged_ids.add(shot_id)
            issues.append(
                {
                    "id": shot_id,
                    "type": "polyphone",
                    "dialogue": text,
                    "char": ch,
                    "positions": positions,
                    "readings": readings,
                    "suggestion": guide,
                }
            )

    return {
        "ok": len(issues) == 0,
        "max_chars": max_chars,
        "total_shots": len(entries),
        "flagged_shots": len(flagged_ids),
        "summary": {
            "too_long": too_long_count,
            "polyphone": polyphone_count,
        },
        "issues": issues,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Check shot dialogues for high-risk Chinese polyphones and maximum "
            "spoken length (default <= 15 chars). Outputs JSON. Exit 0 if clean, "
            "2 if issues are found, 1 on input error."
        )
    )
    parser.add_argument("path", nargs="?", help="Path to JSON or plain-text script file.")
    parser.add_argument("--stdin", action="store_true", help="Read input from stdin.")
    parser.add_argument(
        "--format",
        choices=("auto", "json", "text"),
        default="auto",
        help="Input format (default: auto).",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=15,
        help="Maximum spoken characters per shot (default: 15).",
    )
    parser.add_argument(
        "--allow",
        default="",
        help="Comma-separated characters manually verified/waived for TTS reading.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.max_chars <= 0:
        print(json.dumps({"ok": False, "error": "--max-chars must be positive"}, ensure_ascii=False))
        return 1

    allow_chars = {ch.strip() for ch in args.allow.split(",") if ch.strip()}
    try:
        entries = load_entries(args.path, args.stdin, args.format)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    report = check_entries(entries, args.max_chars, allow_chars)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
