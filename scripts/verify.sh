#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="fast"

usage() {
  cat <<'EOF'
Usage: verify.sh [--fast | --live]

Options:
  --fast    Run static validation, LICENSE/.gitignore checks, frontmatter/tool checks,
            full-repo markdown link checks, hygiene scan, CLI smoke tests, and negative test (default)
  --live    Run all --fast checks plus live installation checks via 'agy plugin list --json'
  -h, --help  Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fast)
      MODE="fast"
      shift
      ;;
    --live)
      MODE="live"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

PASS_COUNT=0
FAIL_COUNT=0

pass() {
  PASS_COUNT=$((PASS_COUNT + 1))
  echo "[PASS] $1"
}

fail() {
  FAIL_COUNT=$((FAIL_COUNT + 1))
  echo "[FAIL] $1" >&2
}

if ! command -v agy >/dev/null 2>&1; then
  fail "'agy' CLI not found in PATH"
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  fail "'python3' not found in PATH"
  exit 1
fi

TMP_WORK="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_WORK"
}
trap cleanup EXIT

# Repo root checks: LICENSE and .gitignore
if [[ -f "${REPO_ROOT}/LICENSE" ]]; then
  pass "repo root: LICENSE exists"
else
  fail "repo root: LICENSE is missing"
fi

if [[ -f "${REPO_ROOT}/.gitignore" ]] && grep -qxF ".agi/" "${REPO_ROOT}/.gitignore"; then
  pass "repo root: .gitignore includes .agi/"
else
  fail "repo root: .gitignore missing or does not include .agi/"
fi

# Discover initialized top-level plugin suites (dirs containing plugin.json)
PLUGIN_DIRS=()
for entry in "${REPO_ROOT}"/*; do
  [[ -d "$entry" ]] || continue
  base="$(basename "$entry")"
  case "$base" in
    .git|scripts|plugins)
      continue
      ;;
  esac
  if [[ -f "${entry}/plugin.json" ]]; then
    PLUGIN_DIRS+=("$entry")
  else
    echo "[INFO] skipped uninitialized suite: ${base}"
  fi
done

if [[ "${#PLUGIN_DIRS[@]}" -eq 0 ]]; then
  fail "no initialized plugin directories (with plugin.json) found under ${REPO_ROOT}"
  echo ""
  echo "Summary (${MODE}): ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
  exit 1
fi

# Positive check 1: strict plugin validation per initialized suite
for PLUGIN_DIR in "${PLUGIN_DIRS[@]}"; do
  REL_PLUGIN="${PLUGIN_DIR#${REPO_ROOT}/}"
  if VALIDATE_OUT="$(agy plugin validate --strict "$PLUGIN_DIR" 2>&1)"; then
    pass "agy plugin validate --strict ${REL_PLUGIN}"
  else
    fail "agy plugin validate --strict ${REL_PLUGIN}"
    echo "$VALIDATE_OUT" >&2
  fi
done

# Positive checks: stdlib Python validator across all suites + whole-repo links & hygiene scan
if PY_RESULT="$(python3 - "$REPO_ROOT" "${PLUGIN_DIRS[@]}" <<'PY'
import glob
import json
import os
import re
import sys

repo_root = sys.argv[1]
plugin_dirs = sys.argv[2:]

ALLOWED_TOOLS = {
    "read_file",
    "write_file",
    "edit_file",
    "run_command",
    "search_web",
    "ask_question",
    "invoke_subagent",
    "send_message",
}

def strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val

def parse_frontmatter(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing opening YAML frontmatter '---'")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError(f"{path}: missing closing YAML frontmatter '---'")
    raw = text[4:end]
    data = {}
    current_key = None
    for line in raw.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if re.match(r"^\s*-\s+", line):
            if current_key is None:
                raise ValueError(f"{path}: orphan YAML list item: {line}")
            item = strip_quotes(re.sub(r"^\s*-\s+", "", line))
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(item)
            continue
        if current_key is not None and line.startswith((" ", "\t")) and isinstance(data.get(current_key), str):
            data[current_key] = (data[current_key] + " " + line.strip()).strip()
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        current_key = key
        if val in ("", ">", "|", ">-", "|-"):
            data[key] = ""
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [strip_quotes(x) for x in inner.split(",") if x.strip()] if inner else []
        else:
            data[key] = strip_quotes(val)
    return data

def strip_fenced_code(md_text: str) -> str:
    # Remove fenced code blocks so code examples are not treated as markdown links
    return re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)

errors = []
checks_passed = []

ref_pattern = re.compile(
    r"(?:`|\()((?:references/|\.\./skills/|\.\./[a-z0-9-]+/)[A-Za-z0-9_./*-]+)(?:`|\))"
)
# Match markdown links (allowing inline backticks inside link text) before standalone inline code spans
md_link_pattern = re.compile(r"\[(?:`[^`\n]*`|[^\]`])+\]\(([^)]+)\)|`[^`\n]*`")

# Leak-guard tokens constructed dynamically so this script does not self-match
leaked_tokens = [
    ".ml-" + "topbar",
    "agy-" + "pet",
    "Capacitor" + "Http",
    "isNative" + "Platform",
    "\u5728\u7ebf\u89d2\u8272\u5305",
    "api." + "github.com",
    "music.163." + "com/playlist",
    "beneath-the-" + "daylight",
    "\u767d\u663c\u4e4b\u4e0b",
    "open" + "EdmStudio",
    "open" + "Novels",
    "open" + "Dict",
]

READ_ONLY_JUDGES = {
    "pm-critic.md",
    "movie-qc.md",
    "music-master-qc.md",
    "agi-verifier.md",
    "ops-auditor.md",
}

seen_plugins = {}
seen_agents = {}
seen_skills = {}
py_scripts_checked = 0
py_err_before = 0
md_link_docs = []

root_readme = os.path.join(repo_root, "README.md")
if os.path.isfile(root_readme):
    md_link_docs.append(root_readme)

for plugin_dir in plugin_dirs:
    rel_suite = os.path.relpath(plugin_dir, repo_root)
    manifest_path = os.path.join(plugin_dir, "plugin.json")
    manifest = {}
    plugin_name = ""
    plugin_version = ""
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        plugin_name = str(manifest.get("name", "")).strip()
        plugin_version = str(manifest.get("version", "")).strip()
        if not plugin_name:
            errors.append(f"{rel_suite}/plugin.json: missing 'name'")
        else:
            seen_plugins.setdefault(plugin_name, []).append(rel_suite)
        if not plugin_version:
            errors.append(f"{rel_suite}/plugin.json: missing 'version'")
        if plugin_name and plugin_version:
            checks_passed.append(f"{rel_suite}: manifest ({plugin_name} v{plugin_version})")
    except Exception as e:
        errors.append(f"{rel_suite}/plugin.json: failed to parse: {e}")

    suite_readme = os.path.join(plugin_dir, "README.md")
    if os.path.isfile(suite_readme):
        md_link_docs.append(suite_readme)

    # Check agents/*.md
    agent_files = sorted(glob.glob(os.path.join(plugin_dir, "agents", "*.md")))
    agent_err_before = len(errors)
    if not agent_files:
        errors.append(f"{rel_suite}: no agent markdown files found under agents/")
    for af in agent_files:
        base = os.path.basename(af)
        try:
            fm = parse_frontmatter(af)
        except Exception as e:
            errors.append(str(e))
            continue
        for req in ("name", "description", "tools"):
            if not fm.get(req):
                errors.append(f"{rel_suite}/agents/{base}: missing required frontmatter key '{req}'")
        agent_name = str(fm.get("name", "")).strip()
        if agent_name:
            seen_agents.setdefault(agent_name, []).append(f"{rel_suite}/agents/{base}")
        tools = fm.get("tools", [])
        if not isinstance(tools, list) or not tools:
            errors.append(f"{rel_suite}/agents/{base}: 'tools' must be a non-empty list")
            continue
        unknown = [t for t in tools if t not in ALLOWED_TOOLS]
        if unknown:
            errors.append(f"{rel_suite}/agents/{base}: unknown/disallowed tool(s): {unknown}")
        if base in READ_ONLY_JUDGES:
            forbidden = [t for t in ("write_file", "edit_file") if t in tools]
            if forbidden:
                errors.append(f"{rel_suite}/agents/{base}: forbidden write tool(s) present: {forbidden}")
        if base == "pm-scout.md":
            forbidden = [t for t in ("write_file", "edit_file", "run_command") if t in tools]
            if forbidden:
                errors.append(f"{rel_suite}/agents/{base}: forbidden tool(s) present: {forbidden}")
    if agent_files and len(errors) == agent_err_before:
        checks_passed.append(f"{rel_suite}: agents frontmatter & tool policy ({len(agent_files)} files)")

    # Check skills/*/SKILL.md
    skill_files = sorted(glob.glob(os.path.join(plugin_dir, "skills", "*", "SKILL.md")))
    ref_files = sorted(
        glob.glob(os.path.join(plugin_dir, "skills", "*", "references", "**", "*.md"), recursive=True)
    )
    md_link_docs.extend(agent_files)
    md_link_docs.extend(skill_files)
    md_link_docs.extend(ref_files)

    skill_err_before = len(errors)
    if not skill_files:
        errors.append(f"{rel_suite}: no skill SKILL.md files found under skills/*/")
    for sf in skill_files:
        skill_dir_name = os.path.basename(os.path.dirname(sf))
        try:
            fm = parse_frontmatter(sf)
        except Exception as e:
            errors.append(str(e))
            continue
        skill_name = str(fm.get("name", "")).strip()
        if skill_name != skill_dir_name:
            errors.append(
                f"{rel_suite}/skills/{skill_dir_name}/SKILL.md: frontmatter name '{skill_name}' != directory '{skill_dir_name}'"
            )
        if skill_name:
            seen_skills.setdefault(skill_name, []).append(f"{rel_suite}/skills/{skill_dir_name}")
        if not str(fm.get("description", "")).strip():
            errors.append(f"{rel_suite}/skills/{skill_dir_name}/SKILL.md: empty or missing description")
    if skill_files and len(errors) == skill_err_before:
        checks_passed.append(f"{rel_suite}: skills frontmatter ({len(skill_files)} skills)")

    # Check Python syntax via compile() (no .pyc files written into repo)
    py_files = sorted(glob.glob(os.path.join(plugin_dir, "skills", "*", "scripts", "*.py")))
    for py_path in py_files:
        rel_py = os.path.relpath(py_path, repo_root)
        try:
            with open(py_path, "r", encoding="utf-8") as f:
                src = f.read()
            compile(src, rel_py, "exec")
            py_scripts_checked += 1
        except Exception as e:
            py_err_before += 1
            errors.append(f"{rel_py}: python syntax error: {e}")

    # Check relative references inside agents/*.md and skills/*/SKILL.md
    ref_count = 0
    ref_err_before = len(errors)
    for doc in agent_files + skill_files:
        rel_doc = os.path.relpath(doc, repo_root)
        base_dir = os.path.dirname(doc)
        with open(doc, "r", encoding="utf-8") as f:
            content = f.read()
        seen = set()
        for m in ref_pattern.finditer(content):
            ref_path = m.group(1).strip()
            if ref_path in seen or "..." in ref_path:
                continue
            seen.add(ref_path)
            ref_count += 1
            target = os.path.normpath(os.path.join(base_dir, ref_path))
            if "*" in ref_path:
                glob_parent = target
                while "*" in glob_parent:
                    glob_parent = os.path.dirname(glob_parent)
                if not os.path.isdir(glob_parent):
                    errors.append(f"{rel_doc}: glob reference parent dir missing: {ref_path}")
            else:
                if not os.path.exists(target):
                    errors.append(f"{rel_doc}: referenced path does not exist: {ref_path}")
    if len(errors) == ref_err_before:
        checks_passed.append(f"{rel_suite}: relative references resolved ({ref_count} checked)")

    # Leak guard across ALL initialized suites
    leak_err_before = len(errors)
    plugin_text_files = 0
    for root, dirs, files in os.walk(plugin_dir):
        dirs[:] = [d for d in dirs if d not in (".git",)]
        for fn in files:
            fpath = os.path.join(root, fn)
            rel = os.path.relpath(fpath, repo_root)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    body = f.read()
            except UnicodeDecodeError:
                continue
            plugin_text_files += 1
            for tok in leaked_tokens:
                if tok in body:
                    errors.append(f"leak guard: forbidden token '{tok}' found in {rel}")
    if len(errors) == leak_err_before:
        checks_passed.append(f"{rel_suite}: plugin leak guard ({plugin_text_files} files)")

    # Suite-specific version sync check for open-pm
    if plugin_name == "open-pm":
        version_err_before = len(errors)
        collector_path = os.path.join(
            plugin_dir, "skills", "pm-review", "scripts", "collect_evidence.mjs"
        )
        try:
            with open(collector_path, "r", encoding="utf-8") as f:
                collector_src = f.read()
            m_field = re.search(r"version:\s*['\"]([^'\"]+)['\"]", collector_src)
            m_comment = re.search(r"open-pm v([0-9]+\.[0-9]+\.[0-9]+)", collector_src)
            if not m_field:
                errors.append(f"{rel_suite}: version sync: collect_evidence.mjs missing JSON version field")
            elif plugin_version and m_field.group(1) != plugin_version:
                errors.append(
                    f"{rel_suite}: version sync: collect_evidence.mjs version '{m_field.group(1)}' != plugin.json '{plugin_version}'"
                )
            if m_comment and plugin_version and m_comment.group(1) != plugin_version:
                errors.append(
                    f"{rel_suite}: version sync: collect_evidence.mjs header comment 'v{m_comment.group(1)}' != plugin.json 'v{plugin_version}'"
                )
        except Exception as e:
            errors.append(f"{rel_suite}: version sync: failed to read collect_evidence.mjs: {e}")
        if len(errors) == version_err_before:
            checks_passed.append(f"{rel_suite}: collector version sync ({plugin_version})")

# Full-repo markdown [text](path) relative link check
md_link_err_before = len(errors)
md_links_checked = 0
for doc in sorted(set(md_link_docs)):
    rel_doc = os.path.relpath(doc, repo_root)
    base_dir = os.path.dirname(doc)
    with open(doc, "r", encoding="utf-8") as f:
        raw_content = f.read()
    content = strip_fenced_code(raw_content)
    for m in md_link_pattern.finditer(content):
        if m.group(1) is None:
            continue
        target_expr = m.group(1).strip()
        if not target_expr:
            continue
        raw_url = target_expr.split()[0].strip("<>")
        if (
            raw_url.startswith("#")
            or raw_url.startswith("http://")
            or raw_url.startswith("https://")
            or raw_url.startswith("mailto:")
        ):
            continue
        path_part = raw_url.split("#", 1)[0].split("?", 1)[0]
        if not path_part:
            continue
        md_links_checked += 1
        target = os.path.normpath(os.path.join(base_dir, path_part))
        if not os.path.exists(target):
            errors.append(f"{rel_doc}: dead markdown relative link: {raw_url}")
if len(errors) == md_link_err_before:
    checks_passed.append(
        f"full-repo markdown relative links ({md_links_checked} links across {len(set(md_link_docs))} files)"
    )

# Global uniqueness checks across all initialized suites
uniq_err_before = len(errors)
for kind, mapping in (
    ("plugin", seen_plugins),
    ("agent", seen_agents),
    ("skill", seen_skills),
):
    for name, locs in sorted(mapping.items()):
        if len(locs) > 1:
            errors.append(f"uniqueness: duplicate {kind} name '{name}' found in {locs}")
if len(errors) == uniq_err_before:
    checks_passed.append(
        f"global uniqueness ({len(seen_plugins)} plugins, {len(seen_agents)} agents, {len(seen_skills)} skills)"
    )

if py_err_before == 0:
    checks_passed.append(f"python syntax check ({py_scripts_checked} scripts via compile())")

# Whole-repo hygiene scan (avoid literal forbidden substrings in this script)
forbidden_user_prefix = "/" + "Users" + "/"
forbidden_mermaid_fence = "`" * 3 + "mermaid"
hygiene_err_before = len(errors)
scanned_files = 0
for root, dirs, files in os.walk(repo_root):
    dirs[:] = [d for d in dirs if d not in (".git",)]
    for fn in files:
        fpath = os.path.join(root, fn)
        rel = os.path.relpath(fpath, repo_root)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                body = f.read()
        except UnicodeDecodeError:
            continue
        scanned_files += 1
        if forbidden_user_prefix in body:
            errors.append(f"hygiene: hardcoded personal path prefix found in {rel}")
        if forbidden_mermaid_fence in body:
            errors.append(f"hygiene: disallowed mermaid fence found in {rel}")
if len(errors) == hygiene_err_before:
    checks_passed.append(f"repo hygiene scan ({scanned_files} text files)")

for msg in checks_passed:
    print(f"[PASS] {msg}")
if errors:
    for err in errors:
        print(f"[FAIL] {err}", file=sys.stderr)
    sys.exit(1)
PY
)"; then
  echo "$PY_RESULT"
  ADDED_PASS="$(printf '%s\n' "$PY_RESULT" | grep -c '^\[PASS\]' || true)"
  PASS_COUNT=$((PASS_COUNT + ADDED_PASS))
else
  [[ -n "$PY_RESULT" ]] && echo "$PY_RESULT"
  FAIL_COUNT=$((FAIL_COUNT + 1))
fi

# Embedded real CLI 1-positive + 1-negative smoke tests (--fast and --live)
if SMOKE_OUT="$(python3 - "$REPO_ROOT" "$TMP_WORK" <<'PY'
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

repo_root = Path(sys.argv[1])
tmp_dir = Path(sys.argv[2]) / "smoke"
tmp_dir.mkdir(parents=True, exist_ok=True)

passed = []
errors = []

def run_cli(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=False)

def expect_rc(label, cmd, expected):
    proc = run_cli(cmd)
    if proc.returncode != expected:
        errors.append(
            f"smoke {label}: expected exit {expected}, got {proc.returncode}; "
            f"stdout={proc.stdout.strip()!r} stderr={proc.stderr.strip()!r}"
        )
        return None
    return proc

# 1. movie-agent CLI smoke tests
movie_dir = repo_root / "movie-agent"
if movie_dir.is_dir():
    poly_py = movie_dir / "skills" / "movie-script" / "scripts" / "polyphone_check.py"
    clean_json = tmp_dir / "poly_clean.json"
    clean_json.write_text(
        json.dumps([{"id": "S001", "dialogue": "风停了"}, {"id": "S002", "dialogue": "天快亮了"}], ensure_ascii=False),
        encoding="utf-8",
    )
    bad_txt = tmp_dir / "poly_bad.txt"
    bad_txt.write_text("S001: 请立刻打开校表仔细检查今天晚上的每一个细节\n", encoding="utf-8")

    ok_before = len(errors)
    p_pos = expect_rc("polyphone_check pos", [sys.executable, str(poly_py), str(clean_json)], 0)
    if p_pos is not None:
        data = json.loads(p_pos.stdout)
        if not data.get("ok"):
            errors.append(f"smoke polyphone_check pos: expected ok=true, got {data}")
    p_neg = expect_rc("polyphone_check neg", [sys.executable, str(poly_py), str(bad_txt)], 2)
    if p_neg is not None:
        data = json.loads(p_neg.stdout)
        issues = data.get("issues", [])
        if not any(i.get("type") == "too_long" for i in issues):
            errors.append(f"smoke polyphone_check neg: expected too_long issue, got {data}")
        if not any(i.get("type") == "polyphone" and i.get("char") == "校" for i in issues):
            errors.append(f"smoke polyphone_check neg: expected polyphone issue for '校', got {data}")
    if len(errors) == ok_before:
        passed.append("smoke test: polyphone_check.py (pos exit 0, neg exit 2 with '校' + too_long)")

    manifest_py = movie_dir / "skills" / "movie-shoot" / "scripts" / "shot_manifest_tool.py"
    manifest_path = tmp_dir / "manifest.json"
    ok_before = len(errors)
    expect_rc(
        "shot_manifest init",
        [sys.executable, str(manifest_py), "init", "--manifest", str(manifest_path), "--shots", "3", "--max-retries", "1"],
        0,
    )
    expect_rc(
        "shot_manifest claim gpu-1",
        [sys.executable, str(manifest_py), "next-batch", "--manifest", str(manifest_path), "--size", "1", "--claim", "--worker", "gpu-1"],
        0,
    )
    expect_rc(
        "shot_manifest recover-stale gpu-1",
        [sys.executable, str(manifest_py), "recover-stale", "--manifest", str(manifest_path), "--worker", "gpu-1"],
        0,
    )
    expect_rc(
        "shot_manifest claim gpu-2",
        [sys.executable, str(manifest_py), "next-batch", "--manifest", str(manifest_path), "--size", "1", "--claim", "--worker", "gpu-2"],
        0,
    )
    expect_rc(
        "shot_manifest mark S001 done",
        [sys.executable, str(manifest_py), "mark", "--manifest", str(manifest_path), "--id", "S001", "--status", "done"],
        0,
    )
    expect_rc(
        "shot_manifest mark S002 failed",
        [sys.executable, str(manifest_py), "mark", "--manifest", str(manifest_path), "--id", "S002", "--status", "failed", "--error", "timeout"],
        0,
    )
    expect_rc(
        "shot_manifest requeue S002 (1st)",
        [sys.executable, str(manifest_py), "requeue", "--manifest", str(manifest_path), "--id", "S002", "--error", "retry 1"],
        0,
    )
    expect_rc(
        "shot_manifest requeue S002 (2nd limit)",
        [sys.executable, str(manifest_py), "requeue", "--manifest", str(manifest_path), "--id", "S002", "--error", "retry 2"],
        3,
    )
    expect_rc(
        "shot_manifest requeue S001 (done)",
        [sys.executable, str(manifest_py), "requeue", "--manifest", str(manifest_path), "--id", "S001", "--error", "invalid"],
        1,
    )
    if len(errors) == ok_before:
        passed.append("smoke test: shot_manifest_tool.py (worker claim, recover-stale, retry limit exit 3, done requeue exit 1)")

# 2. music-agent CLI smoke tests
music_dir = repo_root / "music-agent"
if music_dir.is_dir():
    audio_py = music_dir / "skills" / "music-master" / "scripts" / "audio_qc.py"
    wav_path = tmp_dir / "audible_48k.wav"
    sr = 48000
    duration_s = 2
    n_frames = sr * duration_s
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_frames):
            sample = int(12000 * math.sin(2.0 * math.pi * 440.0 * i / sr))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(frames)

    lrc_ok = tmp_dir / "ok_bilingual.lrc"
    lrc_ok.write_text(
        "[ti:Smoke]\n[00:00.50]Line one\n[00:00.50]第一行\n[00:01.20]Line two\n",
        encoding="utf-8",
    )
    lrc_oob = tmp_dir / "oob_order.lrc"
    lrc_oob.write_text(
        "[00:01.50]Second\n[00:00.50]First\n",
        encoding="utf-8",
    )
    lrc_long = tmp_dir / "too_long_ts.lrc"
    lrc_long.write_text(
        "[00:00.50]Start\n[00:05.00]Beyond end\n",
        encoding="utf-8",
    )

    ok_before = len(errors)
    p_wav_ok = expect_rc("audio_qc wav+lrc pos", [sys.executable, str(audio_py), "--lrc", str(lrc_ok), "--audio", str(wav_path)], 0)
    if p_wav_ok is not None:
        data = json.loads(p_wav_ok.stdout)
        if not data.get("ok"):
            errors.append(f"smoke audio_qc wav+lrc pos: expected ok=true, got {data}")
    expect_rc("audio_qc out-of-order lrc neg", [sys.executable, str(audio_py), "--lrc", str(lrc_oob)], 2)
    expect_rc("audio_qc lrc > wav duration neg", [sys.executable, str(audio_py), "--lrc", str(lrc_long), "--audio", str(wav_path)], 2)

    ffmpeg_bin = shutil.which("ffmpeg")
    flac_note = "no ffmpeg"
    if ffmpeg_bin:
        flac_sine = tmp_dir / "sine_96k24b.flac"
        flac_silent = tmp_dir / "silent_96k24b.flac"
        g1 = run_cli([
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=96000:duration=1",
            "-ar", "96000", "-sample_fmt", "s32", "-c:a", "flac", str(flac_sine),
        ])
        g2 = run_cli([
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=96000:cl=stereo",
            "-t", "1", "-ar", "96000", "-sample_fmt", "s32", "-c:a", "flac", str(flac_silent),
        ])
        if g1.returncode != 0 or g2.returncode != 0:
            errors.append(f"smoke audio_qc ffmpeg generation failed: sine={g1.stderr!r} silent={g2.stderr!r}")
        else:
            p_flac_ok = expect_rc("audio_qc flac sine pos", [sys.executable, str(audio_py), "--audio", str(flac_sine)], 0)
            if p_flac_ok is not None:
                data = json.loads(p_flac_ok.stdout)
                sc = (data.get("checks", {}).get("audio", {}).get("header", {}) or {}).get("silence_check")
                if not isinstance(sc, dict) or sc.get("decoder") != "ffmpeg_volumedetect":
                    errors.append(f"smoke audio_qc flac sine pos: expected ffmpeg_volumedetect, got {sc}")
            expect_rc("audio_qc flac silent neg", [sys.executable, str(audio_py), "--audio", str(flac_silent)], 2)
            flac_note = "with 96k/24b FLAC sine pos + silent neg"
    if len(errors) == ok_before:
        passed.append(f"smoke test: audio_qc.py (WAV/LRC pos, order neg, duration neg; {flac_note})")

# 3. agi-agent CLI smoke tests
agi_dir = repo_root / "agi-agent"
if agi_dir.is_dir():
    ledger_py = agi_dir / "skills" / "agi-run" / "scripts" / "state_ledger.py"
    s1 = tmp_dir / "state_pos.json"
    s2 = tmp_dir / "state_breaker.json"

    ok_before = len(errors)
    expect_rc("state_ledger init s1", [sys.executable, str(ledger_py), "init", "--state", str(s1), "--project", "demo", "--mode", "greenfield"], 0)
    expect_rc("state_ledger set-phase s1", [sys.executable, str(ledger_py), "set-phase", "--state", str(s1), "--phase", "PHASE_3_VERIFY", "--preflight-approved"], 0)
    expect_rc("state_ledger add-finding s1", [sys.executable, str(ledger_py), "add-finding", "--state", str(s1), "--id", "F-001", "--severity", "P0", "--title", "demo blocker"], 0)
    expect_rc("state_ledger record-round 1 s1", [sys.executable, str(ledger_py), "record-round", "--state", str(s1), "--round", "1", "--verdict", "PASS", "--verified", "F-001"], 0)
    expect_rc("state_ledger check-breaker s1", [sys.executable, str(ledger_py), "check-breaker", "--state", str(s1)], 0)
    expect_rc("state_ledger duplicate round s1", [sys.executable, str(ledger_py), "record-round", "--state", str(s1), "--round", "1", "--verdict", "PASS"], 1)

    expect_rc("state_ledger init s2", [sys.executable, str(ledger_py), "init", "--state", str(s2), "--project", "demo-breaker", "--mode", "retrofit"], 0)
    expect_rc("state_ledger set-phase s2", [sys.executable, str(ledger_py), "set-phase", "--state", str(s2), "--phase", "PHASE_3_VERIFY", "--preflight-approved"], 0)
    expect_rc("state_ledger add-finding s2", [sys.executable, str(ledger_py), "add-finding", "--state", str(s2), "--id", "F-001", "--severity", "P0", "--title", "stuck blocker"], 0)
    expect_rc("state_ledger fail round 1 s2", [sys.executable, str(ledger_py), "record-round", "--state", str(s2), "--round", "1", "--verdict", "FAIL", "--failed", "F-001"], 0)
    expect_rc("state_ledger fail round 2 s2", [sys.executable, str(ledger_py), "record-round", "--state", str(s2), "--round", "2", "--verdict", "FAIL", "--failed", "F-001"], 0)
    expect_rc("state_ledger check-breaker tripped s2", [sys.executable, str(ledger_py), "check-breaker", "--state", str(s2)], 2)
    expect_rc("state_ledger reset-breaker s2", [sys.executable, str(ledger_py), "reset-breaker", "--state", str(s2), "--reason", "approved new approach"], 0)
    p_cb = expect_rc("state_ledger check-breaker reset s2", [sys.executable, str(ledger_py), "check-breaker", "--state", str(s2)], 0)
    if p_cb is not None:
        cb = json.loads(p_cb.stdout)
        if cb.get("tripped") is not False or cb.get("scopeLock") is not True:
            errors.append(f"smoke state_ledger reset check: expected tripped=false & scopeLock=true, got {cb}")
    if len(errors) == ok_before:
        passed.append("smoke test: state_ledger.py (pos exit 0, dup round exit 1, breaker trip exit 2 -> reset exit 0)")

# 4. ops-agent CLI smoke tests
ops_dir = repo_root / "ops-agent"
if ops_dir.is_dir():
    guard_py = ops_dir / "skills" / "ops-change" / "scripts" / "ops_guard.py"
    audit_py = ops_dir / "skills" / "ops-report" / "scripts" / "report_audit.py"

    ok_before = len(errors)
    p_allow = expect_rc(
        "ops_guard check-cmd L0 pos",
        [sys.executable, str(guard_py), "check-cmd", "--cmd", "df -h", "--level", "L0"],
        0,
    )
    if p_allow is not None:
        data = json.loads(p_allow.stdout)
        if data.get("verdict") != "ALLOW":
            errors.append(f"smoke ops_guard L0 pos: expected ALLOW, got {data}")

    expect_rc(
        "ops_guard pseudo-readonly neg",
        [sys.executable, str(guard_py), "check-cmd", "--cmd", "find / -type f", "--level", "L0"],
        2,
    )
    expect_rc(
        "ops_guard wildcard write neg",
        [sys.executable, str(guard_py), "check-cmd", "--cmd", "systemctl restart 'app*'", "--level", "L2"],
        3,
    )
    p_l4 = expect_rc(
        "ops_guard L4 redline neg",
        [sys.executable, str(guard_py), "check-cmd", "--cmd", "iptables -F", "--level", "L4"],
        4,
    )
    if p_l4 is not None:
        data = json.loads(p_l4.stdout)
        if "【已拦截 · L4】" not in data.get("receipt", ""):
            errors.append(f"smoke ops_guard L4 neg: expected receipt, got {data}")

    expect_rc(
        "ops_guard verify-auth pos",
        [
            sys.executable,
            str(guard_py),
            "verify-auth",
            "--object",
            "/etc/nginx/nginx.conf",
            "--reply",
            "确认执行 L4 /etc/nginx/nginx.conf",
        ],
        0,
    )
    expect_rc(
        "ops_guard verify-auth neg",
        [
            sys.executable,
            str(guard_py),
            "verify-auth",
            "--object",
            "/etc/nginx/nginx.conf",
            "--reply",
            "可以",
        ],
        2,
    )
    p_agg1 = expect_rc(
        "ops_guard aggregate-status precedence pos",
        [sys.executable, str(guard_py), "aggregate-status", "--statuses", "正常", "无权限"],
        0,
    )
    if p_agg1 is not None and json.loads(p_agg1.stdout).get("groupStatus") != "无权限":
        errors.append(f"smoke ops_guard agg1: unexpected output {p_agg1.stdout!r}")
    p_agg2 = expect_rc(
        "ops_guard aggregate-status all-na pos",
        [sys.executable, str(guard_py), "aggregate-status", "--statuses", "不适用", "不适用"],
        0,
    )
    if p_agg2 is not None and json.loads(p_agg2.stdout).get("groupStatus") != "不适用":
        errors.append(f"smoke ops_guard agg2: unexpected output {p_agg2.stdout!r}")
    expect_rc(
        "ops_guard aggregate-status invalid neg",
        [sys.executable, str(guard_py), "aggregate-status", "--statuses", "未知状态"],
        1,
    )
    if len(errors) == ok_before:
        passed.append("smoke test: ops_guard.py (L0 allow, pseudo-ro exit 2, wildcard exit 3, L4 exit 4, auth & 8-state)")

    ok_before = len(errors)
    good_report = tmp_dir / "ops_report_ok.md"
    good_report.write_text(
        "\n".join(
            [
                "# web-01 端口阻断处置记录（2026-12-31）",
                "",
                "> 严重度：P2",
                "",
                "## 1. 概述",
                "对象：web-01；结论：最可能为防火墙误拦（E1）。",
                "",
                "## 2. 时间线",
                "| 时间 | 事件 | 执行人 | 证据 |",
                "| --- | --- | --- | --- |",
                "| 10:00 +08:00 | 探测超时 | ops | E1 |",
                "",
                "## 3. 证据",
                "### E1：端口连通性检查",
                "```text",
                "$ nc -zv -w 2 10.0.0.10 443",
                "timed out",
                "```",
                "### E2：复验输出",
                "```text",
                "$ nc -zv -w 2 10.0.0.10 443",
                "succeeded!",
                "```",
                "",
                "## 4. 根因",
                "最可能为策略误拦。",
                "| # | 假设 | 支持证据 | 反证条件 | 最小验证命令 | 结论 |",
                "| --- | --- | --- | --- | --- | --- |",
                "| H1 | 防火墙丢包 | E1 | 若规则放行且无丢包计数则排除 | `nft list ruleset` | 待验 |",
                "",
                "## 5. 处置与验证",
                "- 动作：L3 精确放行 443 端口",
                "- 授权依据：CHG-20261231-1 | L3 | 用户回复：“确认执行 443 放行”",
                "- 验证结果：已恢复（E2）",
                "",
                "## 6. 遗留风险与盲区",
                "- 未验证：上游安全组审计日志（无权限）",
                "- 暴露面变化：改前 443 拦截 -> 改后仅内网段 10.0.0.0/24 放行",
                "",
                "## 7. 复盘",
                "1. 变更前先导规则快照。",
                "",
                "取证时间点：2026-12-31 10:20 +08:00",
            ]
        ),
        encoding="utf-8",
    )
    bad_report = tmp_dir / "ops_report_bad.md"
    bad_report.write_text(
        "\n".join(
            [
                "# bad-report",
                "## 1. 概述",
                "最可能异常（E9）。",
                "## 2. 时间线",
                "| 10:00 | 超时 | E1 |",
                "## 3. 证据",
                "### E1：占位",
                "## 4. 根因",
                "推测异常。",
                "## 5. 处置与验证",
                "- 动作：L3 修改防火墙",
                "- 授权依据：已获用户确认",
                "## 6. 遗留风险",
                "无",
                "## 7. 复盘",
                "无",
            ]
        ),
        encoding="utf-8",
    )

    p_rep_ok = expect_rc("report_audit pos", [sys.executable, str(audit_py), str(good_report)], 0)
    if p_rep_ok is not None and json.loads(p_rep_ok.stdout).get("ok") is not True:
        errors.append(f"smoke report_audit pos: expected ok=true, got {p_rep_ok.stdout!r}")
    p_rep_neg = expect_rc("report_audit neg", [sys.executable, str(audit_py), str(bad_report)], 2)
    if p_rep_neg is not None:
        codes = {i.get("code") for i in json.loads(p_rep_neg.stdout).get("issues", [])}
        for exp_code in ("DANGLING_EVIDENCE_REF", "MISSING_HYPOTHESIS_TABLE", "WEAK_AUTH_BASIS"):
            if exp_code not in codes:
                errors.append(f"smoke report_audit neg: missing expected code {exp_code}, got {codes}")
    if len(errors) == ok_before:
        passed.append("smoke test: report_audit.py (pos exit 0, neg exit 2 with dangling E9 + hypothesis + weak auth)")

for msg in passed:
    print(f"[PASS] {msg}")
if errors:
    for err in errors:
        print(f"[FAIL] {err}", file=sys.stderr)
    sys.exit(1)
PY
)"; then
  echo "$SMOKE_OUT"
  ADDED_SMOKE="$(printf '%s\n' "$SMOKE_OUT" | grep -c '^\[PASS\]' || true)"
  PASS_COUNT=$((PASS_COUNT + ADDED_SMOKE))
else
  [[ -n "$SMOKE_OUT" ]] && echo "$SMOKE_OUT"
  FAIL_COUNT=$((FAIL_COUNT + 1))
fi

# Negative check: invalid plugin.json missing 'name' must fail strict validation
TMP_BAD="${TMP_WORK}/bad-plugin"
mkdir -p "$TMP_BAD"
printf '{}\n' > "${TMP_BAD}/plugin.json"
if agy plugin validate --strict "$TMP_BAD" >/dev/null 2>&1; then
  fail "negative check: invalid empty plugin.json unexpectedly passed strict validation"
else
  pass "negative check: invalid plugin.json rejected by agy plugin validate --strict"
fi

# Live checks (--live only)
if [[ "$MODE" == "live" ]]; then
  LIVE_JSON="$(agy plugin list --json)"
  if LIVE_OUT="$(python3 - "$REPO_ROOT" "$LIVE_JSON" "${PLUGIN_DIRS[@]}" <<'PY'
import glob
import json
import os
import re
import sys

repo_root = sys.argv[1]
plugins = json.loads(sys.argv[2])
plugin_dirs = sys.argv[3:]
home = os.environ.get("HOME", "")

def strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val

def parse_fm_name(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---", 4)
    if end == -1:
        return ""
    for line in text[4:end].splitlines():
        m = re.match(r"^name:\s*(.+)$", line)
        if m:
            return strip_quotes(m.group(1))
    return ""

errors = []
passed = []

for plugin_dir in plugin_dirs:
    rel_suite = os.path.relpath(plugin_dir, repo_root)
    with open(os.path.join(plugin_dir, "plugin.json"), "r", encoding="utf-8") as f:
        manifest = json.load(f)
    name = str(manifest.get("name", "")).strip()

    live_manifest = os.path.join(home, ".gemini", "config", "plugins", name, "plugin.json")
    if os.path.isfile(live_manifest):
        passed.append(f"live manifest exists at $HOME/.gemini/config/plugins/{name}/plugin.json ({rel_suite})")
    else:
        errors.append(f"live manifest missing at $HOME/.gemini/config/plugins/{name}/plugin.json ({rel_suite})")
        continue

    entry = next((p for p in plugins if p.get("name") == name), None)
    if entry is None:
        errors.append(f"live check: '{name}' not found in agy plugin list --json")
        continue

    suite_errs = []
    if entry.get("enabled") is not True:
        suite_errs.append(f"{name} enabled is {entry.get('enabled')!r}, expected True")

    expected_agents = {
        parse_fm_name(p)
        for p in glob.glob(os.path.join(plugin_dir, "agents", "*.md"))
    } - {""}
    actual_agents = set(entry.get("agents") or [])
    missing_agents = sorted(expected_agents - actual_agents)
    if missing_agents:
        suite_errs.append(f"{name} missing agents: {missing_agents} (actual: {sorted(actual_agents)})")

    expected_skills = {
        parse_fm_name(p)
        for p in glob.glob(os.path.join(plugin_dir, "skills", "*", "SKILL.md"))
    } - {""}
    actual_skills = set(entry.get("skills") or [])
    missing_skills = sorted(expected_skills - actual_skills)
    if missing_skills:
        suite_errs.append(f"{name} missing skills: {missing_skills} (actual: {sorted(actual_skills)})")

    if suite_errs:
        errors.extend(suite_errs)
    else:
        passed.append(
            f"live check: {name} enabled with {len(expected_agents)} agents and {len(expected_skills)} skills"
        )

for msg in passed:
    print(f"[PASS] {msg}")
if errors:
    for e in errors:
        print(f"[FAIL] {e}", file=sys.stderr)
    sys.exit(1)
PY
)"; then
    echo "$LIVE_OUT"
    ADDED_LIVE="$(printf '%s\n' "$LIVE_OUT" | grep -c '^\[PASS\]' || true)"
    PASS_COUNT=$((PASS_COUNT + ADDED_LIVE))
  else
    [[ -n "$LIVE_OUT" ]] && echo "$LIVE_OUT"
    FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
fi

echo ""
echo "Summary (${MODE}): ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
if [[ "$FAIL_COUNT" -ne 0 ]]; then
  exit 1
fi
