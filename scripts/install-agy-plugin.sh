#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PLUGIN_ARG="pm-agent"
PLUGIN_ARG_SET=0
INSTALL_ALL=0
MODE="symlink"
FORCE=0

usage() {
  cat <<'EOF'
Usage: install-agy-plugin.sh [options]

Options:
  --all                   Validate and install all initialized top-level plugin suites
  --plugin <dir-or-name>  Plugin suite directory (e.g. pm-agent) or manifest name (e.g. open-pm) (default: pm-agent)
  --mode <symlink|copy>   Install mode (default: symlink)
  --force                 Replace existing target plugin directory or symlink
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --all)
      INSTALL_ALL=1
      shift
      ;;
    --plugin)
      if [[ $# -lt 2 ]]; then
        echo "Error: --plugin requires a value" >&2
        exit 1
      fi
      PLUGIN_ARG="$2"
      PLUGIN_ARG_SET=1
      shift 2
      ;;
    --mode)
      if [[ $# -lt 2 ]]; then
        echo "Error: --mode requires a value (symlink or copy)" >&2
        exit 1
      fi
      MODE="$2"
      shift 2
      ;;
    --force)
      FORCE=1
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

if [[ "$INSTALL_ALL" -eq 1 && "$PLUGIN_ARG_SET" -eq 1 ]]; then
  echo "Error: --all and --plugin cannot be used together" >&2
  exit 1
fi

if [[ "$MODE" != "symlink" && "$MODE" != "copy" ]]; then
  echo "Error: --mode must be 'symlink' or 'copy' (got '$MODE')" >&2
  exit 1
fi

if ! command -v agy >/dev/null 2>&1; then
  echo "Error: 'agy' CLI not found in PATH" >&2
  exit 1
fi

if [[ "$INSTALL_ALL" -eq 1 ]]; then
  TARGETS="$(python3 - "$REPO_ROOT" <<'PY'
import glob
import json
import os
import sys

repo_root = sys.argv[1]
found = []
for manifest_path in sorted(glob.glob(os.path.join(repo_root, "*", "plugin.json"))):
    plugin_dir = os.path.dirname(manifest_path)
    if os.path.basename(plugin_dir) in (".git", "scripts", "plugins"):
        continue
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    name = str(data.get("name", "")).strip()
    if not name or "/" in name or name in (".", ".."):
        print(f"Error: invalid manifest 'name' ({name!r}) in {manifest_path}", file=sys.stderr)
        sys.exit(1)
    found.append((plugin_dir, name))

if not found:
    print(f"Error: no initialized plugin suites (with plugin.json) found under {repo_root}", file=sys.stderr)
    sys.exit(1)

for plugin_dir, name in found:
    print(f"{plugin_dir}\t{name}")
PY
)" || exit 1
else
  if [[ "$PLUGIN_ARG" == *"/"* || "$PLUGIN_ARG" == "." || "$PLUGIN_ARG" == ".." || -z "$PLUGIN_ARG" ]]; then
    echo "Error: invalid plugin selector: '$PLUGIN_ARG'" >&2
    exit 1
  fi

  TARGETS="$(python3 - "$REPO_ROOT" "$PLUGIN_ARG" <<'PY'
import glob
import json
import os
import sys

repo_root, arg = sys.argv[1], sys.argv[2]

def read_manifest_name(plugin_dir: str):
    manifest_path = os.path.join(plugin_dir, "plugin.json")
    if not os.path.isfile(manifest_path):
        return None
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return str(data.get("name", "")).strip()

candidates = [
    os.path.join(repo_root, arg),
    os.path.join(repo_root, "plugins", arg),
]
for cand in candidates:
    if os.path.isfile(os.path.join(cand, "plugin.json")):
        name = read_manifest_name(cand)
        print(f"{cand}\t{name}")
        sys.exit(0)

for manifest_path in sorted(glob.glob(os.path.join(repo_root, "*", "plugin.json"))):
    plugin_dir = os.path.dirname(manifest_path)
    if os.path.basename(plugin_dir) in (".git", "scripts", "plugins"):
        continue
    try:
        name = read_manifest_name(plugin_dir)
    except Exception:
        continue
    if name == arg:
        print(f"{plugin_dir}\t{name}")
        sys.exit(0)

sys.exit(1)
PY
)" || {
    echo "Error: plugin '${PLUGIN_ARG}' not found under ${REPO_ROOT}/<suite>/, ${REPO_ROOT}/plugins/, or by manifest name" >&2
    exit 1
  }
fi

resolve_path() {
  python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"
}

PLUGIN_SRCS=()
MANIFEST_NAMES=()

while IFS=$'\t' read -r PLUGIN_SRC MANIFEST_NAME; do
  [[ -n "$PLUGIN_SRC" ]] || continue
  if [[ -z "$MANIFEST_NAME" || "$MANIFEST_NAME" == *"/"* || "$MANIFEST_NAME" == "." || "$MANIFEST_NAME" == ".." ]]; then
    echo "Error: invalid manifest 'name' ('${MANIFEST_NAME}') in ${PLUGIN_SRC}/plugin.json" >&2
    exit 1
  fi
  PLUGIN_SRCS+=("$PLUGIN_SRC")
  MANIFEST_NAMES+=("$MANIFEST_NAME")
done <<< "$TARGETS"

# Validate all selected plugins before making any changes
for i in "${!PLUGIN_SRCS[@]}"; do
  PLUGIN_SRC="${PLUGIN_SRCS[$i]}"
  MANIFEST_NAME="${MANIFEST_NAMES[$i]}"
  SUITE_REL="${PLUGIN_SRC#${REPO_ROOT}/}"
  echo "Validating plugin '${MANIFEST_NAME}' (${SUITE_REL})..."
  agy plugin validate --strict "$PLUGIN_SRC"
done

DEST_BASE="${HOME}/.gemini/config/plugins"
mkdir -p "$DEST_BASE"

for i in "${!PLUGIN_SRCS[@]}"; do
  PLUGIN_SRC="${PLUGIN_SRCS[$i]}"
  MANIFEST_NAME="${MANIFEST_NAMES[$i]}"
  DEST="${DEST_BASE}/${MANIFEST_NAME}"
  SRC_REAL="$(resolve_path "$PLUGIN_SRC")"

  if [[ "$MODE" == "symlink" ]]; then
    if [[ -L "$DEST" ]]; then
      TARGET_REAL="$(resolve_path "$DEST")"
      if [[ "$TARGET_REAL" == "$SRC_REAL" ]]; then
        echo "Already installed (idempotent symlink): ${DEST} -> ${SRC_REAL}"
      elif [[ "$FORCE" -eq 1 ]]; then
        rm -f "$DEST"
        ln -s "$PLUGIN_SRC" "$DEST"
        echo "Replaced symlink: ${DEST} -> ${PLUGIN_SRC}"
      else
        echo "Error: ${DEST} is already a symlink pointing to ${TARGET_REAL} (expected ${SRC_REAL}). Re-run with --force to replace." >&2
        exit 1
      fi
    elif [[ -e "$DEST" ]]; then
      if [[ "$FORCE" -eq 1 ]]; then
        rm -rf "$DEST"
        ln -s "$PLUGIN_SRC" "$DEST"
        echo "Replaced existing directory with symlink: ${DEST} -> ${PLUGIN_SRC}"
      else
        echo "Error: ${DEST} already exists and is not a symlink. Re-run with --force to replace." >&2
        exit 1
      fi
    else
      ln -s "$PLUGIN_SRC" "$DEST"
      echo "Installed symlink: ${DEST} -> ${PLUGIN_SRC}"
    fi
  else
    if [[ -L "$DEST" || -e "$DEST" ]]; then
      if [[ "$FORCE" -eq 1 ]]; then
        rm -rf "$DEST"
      else
        echo "Error: ${DEST} already exists. Re-run with --force to replace." >&2
        exit 1
      fi
    fi
    mkdir -p "$DEST"
    cp -R "${PLUGIN_SRC}/." "$DEST/"
    echo "Installed copy: ${PLUGIN_SRC} -> ${DEST}"
  fi
done

INSTALLED_SUMMARY="$(IFS=', '; echo "${MANIFEST_NAMES[*]}")"
cat <<EOF

Next steps:
  1. Run 'agy plugin list' (or './scripts/verify.sh --live') to confirm enabled: ${INSTALLED_SUMMARY}
  2. Open Antigravity App -> Plugins -> Installed to inspect details.
  3. Switch to the 'Software Engineering' layout to see the Custom Agents section.
EOF
