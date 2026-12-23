#!/usr/bin/env bash
set -euo pipefail

CANON="$HOME/.agents/skills"
LINK_CODEX=0

for arg in "$@"; do
  case "$arg" in
    --link-codex) LINK_CODEX=1 ;;
    -h|--help)
      echo "Usage: sync-skills.sh [--link-codex]"
      echo "Syncs all skills from ~/.agents/skills/ across agy, claude, codex, and cursor."
      echo "  --link-codex  Also symlink each skill into ~/.codex/skills/ (only for older Codex builds)."
      exit 0
      ;;
    *)
      echo "Error: unknown argument '$arg'" >&2
      exit 1
      ;;
  esac
done

if [[ ! -d "$CANON" ]]; then
  echo "Error: canonical directory not found: $CANON" >&2
  exit 1
fi

# Collect canonical skill names (directories containing SKILL.md)
SKILLS=()
for dir in "$CANON"/*/; do
  [[ -d "$dir" ]] || continue
  name="$(basename "$dir")"
  [[ -f "$dir/SKILL.md" ]] || continue
  SKILLS+=("$name")
done
TOTAL="${#SKILLS[@]}"

# 1. Claude Code (~/.claude/skills/<name> -> ~/.agents/skills/<name>)
CLAUDE_DIR="$HOME/.claude/skills"
mkdir -p "$CLAUDE_DIR"

# Remove stale broken symlinks targeting $CANON/*
for entry in "$CLAUDE_DIR"/*; do
  [[ -L "$entry" ]] || continue
  target="$(readlink "$entry")"
  if [[ "$target" == "$CANON/"* && ! -e "$entry" ]]; then
    rm "$entry"
  fi
done

for name in "${SKILLS[@]}"; do
  [[ "$name" == "synced" ]] && continue
  dest="$CLAUDE_DIR/$name"
  if [[ -L "$dest" ]]; then
    if [[ "$(readlink "$dest")" == "$CANON/$name" ]]; then
      continue
    fi
    rm "$dest"
  elif [[ -e "$dest" ]]; then
    rm -rf "$dest"
  fi
  ln -s "$CANON/$name" "$dest"
done

# 1b. Claude Code extras: julia-sciml harness and subagents
#     (~/.claude/julia-sciml -> ~/.agents/julia-sciml, ~/.claude/agents/<x>.md -> ~/.agents/agents/<x>.md)
REPO="$(dirname "$CANON")"
link_into_place() {
  local src="$1" dest="$2"
  if [[ -L "$dest" ]]; then
    [[ "$(readlink "$dest")" == "$src" ]] && return 0
    rm "$dest"
  elif [[ -e "$dest" ]]; then
    echo "Warning: $dest exists and is not a symlink; leaving it alone." >&2
    return 0
  fi
  ln -s "$src" "$dest"
}
if [[ -d "$REPO/julia-sciml" ]]; then
  link_into_place "$REPO/julia-sciml" "$HOME/.claude/julia-sciml"
fi
AGENT_LINKS=0
if [[ -d "$REPO/agents" ]]; then
  mkdir -p "$HOME/.claude/agents"
  for agent in "$REPO/agents"/*.md; do
    [[ -f "$agent" ]] || continue
    link_into_place "$agent" "$HOME/.claude/agents/$(basename "$agent")"
    AGENT_LINKS=$((AGENT_LINKS + 1))
  done
fi

# 2. Cursor (~/.cursor/skills -> ~/.agents/skills)
CURSOR_DIR="$HOME/.cursor"
CURSOR_SKILLS="$CURSOR_DIR/skills"
mkdir -p "$CURSOR_DIR"
if [[ -e "$CURSOR_SKILLS" && ! -L "$CURSOR_SKILLS" ]]; then
  if [[ -d "$CURSOR_SKILLS" && -z "$(ls -A "$CURSOR_SKILLS")" ]]; then
    rmdir "$CURSOR_SKILLS"
  else
    echo "Error: $CURSOR_SKILLS exists and is a non-empty real directory; refusing to overwrite." >&2
    exit 1
  fi
fi
ln -sfn "$CANON" "$CURSOR_SKILLS"

# 3. Antigravity (agy): verify ~/.gemini/config/skills.json and keep plugin duplicates symlinked
AGY_SKILLS_JSON="$HOME/.gemini/config/skills.json"
if [[ -f "$AGY_SKILLS_JSON" ]] && grep -qE '~/.agents/skills|/\.agents/skills' "$AGY_SKILLS_JSON"; then
  AGY_JSON_STATUS="OK ($AGY_SKILLS_JSON)"
else
  AGY_JSON_STATUS="WARN (missing ~/.agents/skills in $AGY_SKILLS_JSON)"
fi

PLUGIN_LINKS=0
for plugin_skill in "$HOME/.gemini/config/plugins"/*/skills/*; do
  [[ -e "$plugin_skill" || -L "$plugin_skill" ]] || continue
  name="$(basename "$plugin_skill")"
  if [[ -f "$CANON/$name/SKILL.md" ]]; then
    if [[ -L "$plugin_skill" && "$(readlink "$plugin_skill")" == "$CANON/$name" ]]; then
      PLUGIN_LINKS=$((PLUGIN_LINKS + 1))
      continue
    fi
    rm -rf "$plugin_skill"
    ln -s "$CANON/$name" "$plugin_skill"
    PLUGIN_LINKS=$((PLUGIN_LINKS + 1))
  fi
done

# 4. Codex (~/.codex/skills/): leave .system/ untouched; codex-cli natively reads ~/.agents/skills
CODEX_DIR="$HOME/.codex/skills"
if [[ "$LINK_CODEX" -eq 1 ]]; then
  mkdir -p "$CODEX_DIR"
  for entry in "$CODEX_DIR"/*; do
    [[ -L "$entry" ]] || continue
    target="$(readlink "$entry")"
    if [[ "$target" == "$CANON/"* && ! -e "$entry" ]]; then
      rm "$entry"
    fi
  done
  for name in "${SKILLS[@]}"; do
    [[ "$name" == ".system" ]] && continue
    dest="$CODEX_DIR/$name"
    if [[ -L "$dest" ]]; then
      [[ "$(readlink "$dest")" == "$CANON/$name" ]] && continue
      rm "$dest"
    elif [[ -e "$dest" ]]; then
      rm -rf "$dest"
    fi
    ln -s "$CANON/$name" "$dest"
  done
  CODEX_STATUS="symlinked ($TOTAL skills alongside .system/)"
else
  CODEX_STATUS="native ~/.agents/skills (.system/ untouched)"
fi

echo "Canonical source: $CANON ($TOTAL skills)"
echo "-------------------------------------------------------------"
printf "  %-8s %s\n" "agy"    "$AGY_JSON_STATUS; $PLUGIN_LINKS plugin symlink(s)"
printf "  %-8s %s\n" "claude" "$TOTAL symlink(s) in $CLAUDE_DIR (synced/ untouched); julia-sciml + $AGENT_LINKS subagent(s)"
printf "  %-8s %s\n" "codex"  "$CODEX_STATUS"
printf "  %-8s %s\n" "cursor" "$CURSOR_SKILLS -> $CANON"
