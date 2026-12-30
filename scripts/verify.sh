#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="fast"

usage() {
  cat <<'EOF'
Usage: verify.sh [--fast | --live]

Options:
  --fast    Run static validation, frontmatter/tool checks, path checks, hygiene scan, and negative test (default)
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

PLUGIN_DIR="${REPO_ROOT}/plugins/open-pm"

# Positive check 1: strict plugin validation
if VALIDATE_OUT="$(agy plugin validate --strict "$PLUGIN_DIR" 2>&1)"; then
  pass "agy plugin validate --strict plugins/open-pm"
else
  fail "agy plugin validate --strict plugins/open-pm"
  echo "$VALIDATE_OUT" >&2
fi

# Positive checks 2-7: stdlib Python validator
if python3 - "$REPO_ROOT" "$PLUGIN_DIR" <<'PY'
import glob
import json
import os
import re
import sys

repo_root = sys.argv[1]
plugin_dir = sys.argv[2]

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

errors = []
checks_passed = []

# Check 2: agents/*.md
agent_files = sorted(glob.glob(os.path.join(plugin_dir, "agents", "*.md")))
if not agent_files:
    errors.append("No agent markdown files found under plugins/open-pm/agents/")
for af in agent_files:
    base = os.path.basename(af)
    try:
        fm = parse_frontmatter(af)
    except Exception as e:
        errors.append(str(e))
        continue
    for req in ("name", "description", "tools"):
        if not fm.get(req):
            errors.append(f"agents/{base}: missing required frontmatter key '{req}'")
    tools = fm.get("tools", [])
    if not isinstance(tools, list) or not tools:
        errors.append(f"agents/{base}: 'tools' must be a non-empty list")
        continue
    unknown = [t for t in tools if t not in ALLOWED_TOOLS]
    if unknown:
        errors.append(f"agents/{base}: unknown/disallowed tool(s): {unknown}")
    if base == "pm-critic.md":
        forbidden = [t for t in ("write_file", "edit_file") if t in tools]
        if forbidden:
            errors.append(f"agents/{base}: forbidden write tool(s) present: {forbidden}")
    if base == "pm-scout.md":
        forbidden = [t for t in ("write_file", "edit_file", "run_command") if t in tools]
        if forbidden:
            errors.append(f"agents/{base}: forbidden tool(s) present: {forbidden}")
if agent_files and not any("agents/" in e for e in errors):
    checks_passed.append(f"agents frontmatter & tool policy ({len(agent_files)} files)")

# Check 3: skills/*/SKILL.md
skill_files = sorted(glob.glob(os.path.join(plugin_dir, "skills", "*", "SKILL.md")))
if not skill_files:
    errors.append("No skill SKILL.md files found under plugins/open-pm/skills/*/")
for sf in skill_files:
    skill_dir_name = os.path.basename(os.path.dirname(sf))
    try:
        fm = parse_frontmatter(sf)
    except Exception as e:
        errors.append(str(e))
        continue
    if fm.get("name") != skill_dir_name:
        errors.append(
            f"skills/{skill_dir_name}/SKILL.md: frontmatter name '{fm.get('name')}' != directory '{skill_dir_name}'"
        )
    if not str(fm.get("description", "")).strip():
        errors.append(f"skills/{skill_dir_name}/SKILL.md: empty or missing description")
if skill_files and not any("skills/" in e for e in errors):
    checks_passed.append(f"skills frontmatter ({len(skill_files)} skills)")

# Check 4: relative references inside agents/*.md and skills/*/SKILL.md
ref_pattern = re.compile(
    r"(?:`|\()((?:references/|\.\./skills/|\.\./pm-[a-z0-9-]+/)[A-Za-z0-9_./*-]+)(?:`|\))"
)
ref_count = 0
ref_errors_before = len(errors)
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
            # For glob placeholders like *.md, verify the parent directory exists
            glob_parent = target
            while "*" in glob_parent:
                glob_parent = os.path.dirname(glob_parent)
            if not os.path.isdir(glob_parent):
                errors.append(f"{rel_doc}: glob reference parent dir missing: {ref_path}")
        else:
            if not os.path.exists(target):
                errors.append(f"{rel_doc}: referenced path does not exist: {ref_path}")
if len(errors) == ref_errors_before:
    checks_passed.append(f"relative references resolved ({ref_count} checked)")

# Check 5: whole-repo hygiene scan (avoid literal forbidden substrings in this script)
forbidden_user_prefix = "/" + "Users" + "/"
forbidden_mermaid_fence = "`" * 3 + "mermaid"
hygiene_errors_before = len(errors)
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
if len(errors) == hygiene_errors_before:
    checks_passed.append(f"repo hygiene scan ({scanned_files} text files)")

# Check 6: no leaked project/framework-specific tokens under plugins/open-pm/
# Construct tokens dynamically so this script does not self-match its own scan.
leaked_tokens = [
    ".ml-" + "topbar",
    "agy-" + "pet",
    "Capacitor" + "Http",
    "isNative" + "Platform",
    "\u5728\u7ebf\u89d2\u8272\u5305",
    "api." + "github.com",
]
leak_errors_before = len(errors)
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
if len(errors) == leak_errors_before:
    checks_passed.append(f"plugin leak guard ({plugin_text_files} files)")

# Check 7: collect_evidence.mjs version matches plugin.json version
version_errors_before = len(errors)
manifest_path = os.path.join(plugin_dir, "plugin.json")
collector_path = os.path.join(
    plugin_dir, "skills", "pm-review", "scripts", "collect_evidence.mjs"
)
try:
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    plugin_version = str(manifest.get("version", "")).strip()
    if not plugin_version:
        errors.append("version sync: plugin.json missing 'version'")
except Exception as e:
    plugin_version = ""
    errors.append(f"version sync: failed to read plugin.json: {e}")

try:
    with open(collector_path, "r", encoding="utf-8") as f:
        collector_src = f.read()
    m_field = re.search(r"version:\s*['\"]([^'\"]+)['\"]", collector_src)
    m_comment = re.search(r"open-pm v([0-9]+\.[0-9]+\.[0-9]+)", collector_src)
    if not m_field:
        errors.append("version sync: collect_evidence.mjs missing JSON version field")
    elif plugin_version and m_field.group(1) != plugin_version:
        errors.append(
            f"version sync: collect_evidence.mjs version '{m_field.group(1)}' != plugin.json '{plugin_version}'"
        )
    if m_comment and plugin_version and m_comment.group(1) != plugin_version:
        errors.append(
            f"version sync: collect_evidence.mjs header comment 'v{m_comment.group(1)}' != plugin.json 'v{plugin_version}'"
        )
except Exception as e:
    errors.append(f"version sync: failed to read collect_evidence.mjs: {e}")

if len(errors) == version_errors_before:
    checks_passed.append(f"collector version sync ({plugin_version})")

for msg in checks_passed:
    print(f"[PASS] {msg}")
if errors:
    for err in errors:
        print(f"[FAIL] {err}", file=sys.stderr)
    sys.exit(1)
PY
then
  PASS_COUNT=$((PASS_COUNT + 6))
else
  FAIL_COUNT=$((FAIL_COUNT + 1))
fi

# Negative check: invalid plugin.json missing 'name' must fail strict validation
TMP_BAD="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_BAD"
}
trap cleanup EXIT
printf '{}\n' > "${TMP_BAD}/plugin.json"
if agy plugin validate --strict "$TMP_BAD" >/dev/null 2>&1; then
  fail "negative check: invalid empty plugin.json unexpectedly passed strict validation"
else
  pass "negative check: invalid plugin.json rejected by agy plugin validate --strict"
fi

# Live checks (--live only)
if [[ "$MODE" == "live" ]]; then
  LIVE_MANIFEST="${HOME}/.gemini/config/plugins/open-pm/plugin.json"
  if [[ -f "$LIVE_MANIFEST" ]]; then
    pass "live manifest exists at \$HOME/.gemini/config/plugins/open-pm/plugin.json"
  else
    fail "live manifest missing at \$HOME/.gemini/config/plugins/open-pm/plugin.json"
  fi

  LIVE_JSON="$(agy plugin list --json)"
  if python3 - "$LIVE_JSON" <<'PY'
import json
import sys

plugins = json.loads(sys.argv[1])
entry = next((p for p in plugins if p.get("name") == "open-pm"), None)
if entry is None:
    print("[FAIL] live check: 'open-pm' not found in agy plugin list --json", file=sys.stderr)
    sys.exit(1)

errors = []
if entry.get("enabled") is not True:
    errors.append(f"open-pm enabled is {entry.get('enabled')!r}, expected True")

expected_agents = {"pm-scout", "pm-director", "pm-critic"}
actual_agents = set(entry.get("agents") or [])
missing_agents = sorted(expected_agents - actual_agents)
if missing_agents:
    errors.append(f"open-pm missing agents: {missing_agents} (actual: {sorted(actual_agents)})")

expected_skills = {"pm-kickoff", "pm-refactor", "pm-review"}
actual_skills = set(entry.get("skills") or [])
missing_skills = sorted(expected_skills - actual_skills)
if missing_skills:
    errors.append(f"open-pm missing skills: {missing_skills} (actual: {sorted(actual_skills)})")

if errors:
    for e in errors:
        print(f"[FAIL] live check: {e}", file=sys.stderr)
    sys.exit(1)

print("[PASS] live check: open-pm enabled with all expected agents and skills")
PY
  then
    PASS_COUNT=$((PASS_COUNT + 1))
  else
    FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
fi

echo ""
echo "Summary (${MODE}): ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
if [[ "$FAIL_COUNT" -ne 0 ]]; then
  exit 1
fi
