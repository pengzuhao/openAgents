#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PLUGIN_NAME="open-pm"
MODE="symlink"
FORCE=0

usage() {
  cat <<'EOF'
Usage: install-agy-plugin.sh [options]

Options:
  --plugin <name>       Plugin directory name under plugins/ (default: open-pm)
  --mode <symlink|copy> Install mode (default: symlink)
  --force               Replace existing target plugin directory or symlink
  -h, --help            Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --plugin)
      if [[ $# -lt 2 ]]; then
        echo "Error: --plugin requires a value" >&2
        exit 1
      fi
      PLUGIN_NAME="$2"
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

if [[ "$PLUGIN_NAME" == *"/"* || "$PLUGIN_NAME" == "." || "$PLUGIN_NAME" == ".." || -z "$PLUGIN_NAME" ]]; then
  echo "Error: invalid plugin name: '$PLUGIN_NAME'" >&2
  exit 1
fi

PLUGIN_SRC="${REPO_ROOT}/plugins/${PLUGIN_NAME}"
if [[ ! -f "${PLUGIN_SRC}/plugin.json" ]]; then
  echo "Error: plugin manifest not found at ${PLUGIN_SRC}/plugin.json" >&2
  exit 1
fi

if ! command -v agy >/dev/null 2>&1; then
  echo "Error: 'agy' CLI not found in PATH" >&2
  exit 1
fi

echo "Validating plugin '${PLUGIN_NAME}'..."
agy plugin validate --strict "$PLUGIN_SRC"

DEST_BASE="${HOME}/.gemini/config/plugins"
DEST="${DEST_BASE}/${PLUGIN_NAME}"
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
  1. Run 'agy plugin list' (or './scripts/verify.sh --live') to confirm '${PLUGIN_NAME}' is enabled.
  2. Open Antigravity App -> Plugins -> Installed -> '${PLUGIN_NAME}' to inspect details.
  3. Switch to the 'Software Engineering' layout to see the Custom Agents section.
EOF
