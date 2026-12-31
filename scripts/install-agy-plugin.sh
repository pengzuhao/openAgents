#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PLUGIN_ARG="pm-agent"
MODE="symlink"
FORCE=0

usage() {
  cat <<'EOF'
Usage: install-agy-plugin.sh [options]

Options:
  --plugin <dir-or-name>  Plugin suite directory (e.g. pm-agent) or manifest name (e.g. open-pm) (default: pm-agent)
  --mode <symlink|copy>   Install mode (default: symlink)
  --force                 Replace existing target plugin directory or symlink
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --plugin)
      if [[ $# -lt 2 ]]; then
        echo "Error: --plugin requires a value" >&2
        exit 1
      fi
      PLUGIN_ARG="$2"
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

if [[ "$MODE" != "symlink" && "$MODE" != "copy" ]]; then
  echo "Error: --mode must be 'symlink' or 'copy' (got '$MODE')" >&2
  exit 1
fi

if [[ "$PLUGIN_ARG" == *"/"* || "$PLUGIN_ARG" == "." || "$PLUGIN_ARG" == ".." || -z "$PLUGIN_ARG" ]]; then
  echo "Error: invalid plugin selector: '$PLUGIN_ARG'" >&2
  exit 1
fi

RESOLVED="$(python3 - "$REPO_ROOT" "$PLUGIN_ARG" <<'PY'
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
    name = str(data.get("name", "")).strip()
    return name

candidates = [
    os.path.join(repo_root, arg),
    os.path.join(repo_root, "plugins", arg),
]
for cand in candidates:
    if os.path.isfile(os.path.join(cand, "plugin.json")):
        name = read_manifest_name(cand)
        print(f"{cand}\n{name}")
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
        print(f"{plugin_dir}\n{name}")
        sys.exit(0)

sys.exit(1)
PY
)" || {
  echo "Error: plugin '${PLUGIN_ARG}' not found under ${REPO_ROOT}/<suite>/, ${REPO_ROOT}/plugins/, or by manifest name" >&2
  exit 1
}

PLUGIN_SRC="$(printf '%s\n' "$RESOLVED" | sed -n '1p')"
MANIFEST_NAME="$(printf '%s\n' "$RESOLVED" | sed -n '2p')"

if [[ -z "$MANIFEST_NAME" || "$MANIFEST_NAME" == *"/"* || "$MANIFEST_NAME" == "." || "$MANIFEST_NAME" == ".." ]]; then
  echo "Error: invalid manifest 'name' ('${MANIFEST_NAME}') in ${PLUGIN_SRC}/plugin.json" >&2
  exit 1
fi

if ! command -v agy >/dev/null 2>&1; then
  echo "Error: 'agy' CLI not found in PATH" >&2
  exit 1
fi

SUITE_REL="${PLUGIN_SRC#${REPO_ROOT}/}"
echo "Validating plugin '${MANIFEST_NAME}' (${SUITE_REL})..."
agy plugin validate --strict "$PLUGIN_SRC"

DEST_BASE="${HOME}/.gemini/config/plugins"
DEST="${DEST_BASE}/${MANIFEST_NAME}"
mkdir -p "$DEST_BASE"

resolve_path() {
  python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"
}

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

cat <<EOF

Next steps:
  1. Run 'agy plugin list' (or './scripts/verify.sh --live') to confirm '${MANIFEST_NAME}' is enabled.
  2. Open Antigravity App -> Plugins -> Installed -> '${MANIFEST_NAME}' to inspect details.
  3. Switch to the 'Software Engineering' layout to see the Custom Agents section.
EOF
