#!/usr/bin/env bash
# Link this repository's global guidance, skills, Julia harness and subagents into the
# coding agents installed on this machine.
#
#   bash sync-skills.sh                    # wire up every agent that is installed
#   bash sync-skills.sh --agents claude    # only these agents (comma-separated)
#   bash sync-skills.sh --link-codex       # also link into $CODEX_HOME/skills
#   bash sync-skills.sh --codex-workbench ~/julia-sciml-codex
#                                          # also link the Julia/SciML Codex workbench
#
# Run it with bash rather than ./ so it also works on Termux, where /usr/bin/env
# only exists while termux-exec is active.
#
# Nothing is assumed about the machine:
#   - the repository can live anywhere; its location is read from this script;
#   - an agent counts as installed only if its config folder already exists
#     (each agent creates it on first run), unless named with --agents;
#   - folders are only created inside an installed agent's config folder;
#   - existing real files and folders are never replaced, only reported;
#   - the repository's commit-msg hook is enabled (core.hooksPath=.githooks)
#     only when that setting is unset and .git/hooks holds no hooks of yours.
#
# Config folders honour the agents' own overrides where they have one:
#   Claude Code  ${CLAUDE_CONFIG_DIR:-~/.claude}
#   Codex        ${CODEX_HOME:-~/.codex}
#   Cursor       ~/.cursor
#   Antigravity  ~/.gemini/config
set -euo pipefail

ALL_AGENTS="claude cursor codex agy"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
}

REQUESTED=""
LINK_CODEX=0
CODEX_WB=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --agents) [[ $# -ge 2 ]] || { echo "Error: --agents needs a value" >&2; exit 1; }
              REQUESTED="${2//,/ }"; shift 2 ;;
    --agents=*) REQUESTED="${1#--agents=}"; REQUESTED="${REQUESTED//,/ }"; shift ;;
    --link-codex) LINK_CODEX=1; shift ;;
    --codex-workbench) [[ $# -ge 2 ]] || { echo "Error: --codex-workbench needs a folder" >&2; exit 1; }
                       CODEX_WB="$2"; shift 2 ;;
    --codex-workbench=*) CODEX_WB="${1#--codex-workbench=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Error: unknown argument '$1' (try --help)" >&2; exit 1 ;;
  esac
done
for a in $REQUESTED; do
  if [[ " $ALL_AGENTS " != *" $a "* ]]; then
    echo "Error: unknown agent '$a' (choose from: $ALL_AGENTS)" >&2; exit 1
  fi
done

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
CANON="$REPO/skills"
[[ -d "$CANON" ]] || { echo "Error: no skills/ folder next to this script ($CANON)" >&2; exit 1; }

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
CURSOR_DIR="$HOME/.cursor"
AGY_DIR="$HOME/.gemini/config"

config_dir() {
  case "$1" in
    claude) echo "$CLAUDE_DIR" ;;
    cursor) echo "$CURSOR_DIR" ;;
    codex)  echo "$CODEX_DIR" ;;
    agy)    echo "$AGY_DIR" ;;
  esac
}

# Decide which agents to wire up.
TARGETS=""
for a in $ALL_AGENTS; do
  if [[ -n "$REQUESTED" ]]; then
    if [[ " $REQUESTED " == *" $a "* ]]; then TARGETS="$TARGETS $a"; fi
  elif [[ -d "$(config_dir "$a")" ]]; then
    TARGETS="$TARGETS $a"
  fi
done
wants() { [[ " $TARGETS " == *" $1 "* ]]; }

# Skills in this repository: folders holding a SKILL.md.
SKILLS=()
for dir in "$CANON"/*/; do
  [[ -f "$dir/SKILL.md" ]] || continue
  SKILLS+=("$(basename "$dir")")
done
TOTAL="${#SKILLS[@]}"
[[ "$TOTAL" -gt 0 ]] || { echo "Error: no skills (folders with a SKILL.md) in $CANON" >&2; exit 1; }

warn() { echo "Warning: $*" >&2; }

# Point dest at src. Replaces an existing symlink; never touches a real file or folder.
link_into_place() {
  local src="$1" dest="$2"
  if [[ -L "$dest" ]]; then
    [[ "$(readlink "$dest")" == "$src" ]] && return 0
    rm "$dest"
  elif [[ -e "$dest" ]]; then
    warn "$dest already exists and is not a symlink; left alone"
    return 1
  fi
  ln -s "$src" "$dest"
}

# Keep local instructions and unrelated links intact. All agents read the
# same guidance, which refers to ~/.agents/ZEN.md even for external clones.
link_guidance() {
  local src="$1" dest="$2"
  if [[ ! -f "$src" ]]; then
    warn "missing $src"
  elif [[ "$src" -ef "$dest" ]]; then
    return 0
  elif [[ -e "$dest" || -L "$dest" ]]; then
    warn "$dest already exists; left alone"
  else
    mkdir -p "$(dirname "$dest")"
    ln -s "$src" "$dest"
  fi
}

if wants claude || wants codex || wants agy || wants cursor; then
  link_guidance "$REPO/ZEN.md" "$HOME/.agents/ZEN.md"
  if wants claude; then
    link_guidance "$REPO/AGENTS.md" "$CLAUDE_DIR/rules/agent-skills.md"
  fi
  if wants cursor; then
    link_guidance "$REPO/AGENTS.md" "$CURSOR_DIR/rules/agent-skills.mdc"
  fi
  if wants codex; then
    link_guidance "$REPO/AGENTS.md" "$CODEX_DIR/AGENTS.md"
  fi
  if wants agy; then
    link_guidance "$REPO/AGENTS.md" "$AGY_DIR/rules/agent-skills.md"
  fi
fi

# Link each skill into dir, and drop links into this repository that no longer resolve.
link_each_skill() {
  local dir="$1" entry linked=0
  mkdir -p "$dir"
  for entry in "$dir"/*; do
    if [[ -L "$entry" && ! -e "$entry" && "$(readlink "$entry")" == "$CANON/"* ]]; then rm "$entry"; fi
  done
  for name in "${SKILLS[@]}"; do
    if link_into_place "$CANON/$name" "$dir/$name"; then linked=$((linked + 1)); fi
  done
  echo "$linked"
}

# Claude Code: one link per skill, plus the julia-sciml harness and subagents.
if wants claude; then
  n="$(link_each_skill "$CLAUDE_DIR/skills")"
  extras=""
  if [[ -d "$REPO/julia-sciml" ]] && link_into_place "$REPO/julia-sciml" "$CLAUDE_DIR/julia-sciml"; then
    extras="; julia-sciml linked"
  fi
  agents_linked=0
  if [[ -d "$REPO/agents" ]]; then
    mkdir -p "$CLAUDE_DIR/agents"
    for agent in "$REPO/agents"/*.md; do
      if [[ ! -f "$agent" ]]; then continue; fi
      if link_into_place "$agent" "$CLAUDE_DIR/agents/$(basename "$agent")"; then agents_linked=$((agents_linked + 1)); fi
    done
  fi
  if [[ -f "$REPO/config/claude/CLAUDE.md" ]]; then
    if link_into_place "$REPO/config/claude/CLAUDE.md" "$CLAUDE_DIR/CLAUDE.md"; then
      extras="$extras; CLAUDE.md linked"
    else
      extras="$extras; CLAUDE.md is a real file (link it to config/claude/CLAUDE.md to share instructions)"
    fi
  fi
  STATUS_claude="$n/$TOTAL skill(s) in $CLAUDE_DIR/skills$extras; $agents_linked subagent(s)"
fi

# Cursor: its skills folder becomes a link to this repository's skills/.
if wants cursor; then
  mkdir -p "$CURSOR_DIR"
  if [[ -d "$CURSOR_DIR/skills" && ! -L "$CURSOR_DIR/skills" && -z "$(ls -A "$CURSOR_DIR/skills")" ]]; then
    rmdir "$CURSOR_DIR/skills"
  fi
  if link_into_place "$CANON" "$CURSOR_DIR/skills"; then
    STATUS_cursor="$CURSOR_DIR/skills -> $CANON"
  else
    STATUS_cursor="skipped ($CURSOR_DIR/skills is a real folder with contents)"
  fi
fi

# Codex and Antigravity read the shared ~/.agents/skills location. When the
# repository lives elsewhere, link that location to it (only if it is free).
SHARED="$HOME/.agents/skills"
if wants codex || wants agy; then
  shared_real=""
  if [[ -d "$SHARED" ]]; then shared_real="$(cd "$SHARED" && pwd -P)"; fi
  if [[ "$shared_real" == "$CANON" ]]; then
    SHARED_STATUS="$SHARED is this repository"
  else
    mkdir -p "$HOME/.agents"
    if link_into_place "$CANON" "$SHARED"; then
      SHARED_STATUS="$SHARED -> $CANON"
    else
      SHARED_STATUS="WARN ($SHARED is a real folder, so Codex and Antigravity will not see this repository)"
    fi
  fi
fi

# Codex: reads ~/.agents/skills natively; --link-codex also links into $CODEX_HOME/skills.
# Its global instructions file $CODEX_HOME/AGENTS.md is a link to this repository's AGENTS.md.
if wants codex; then
  codex_rules="AGENTS.md: skipped"
  if [[ -f "$REPO/AGENTS.md" ]]; then
    if link_into_place "$REPO/AGENTS.md" "$CODEX_DIR/AGENTS.md"; then
      codex_rules="AGENTS.md linked"
    else
      codex_rules="AGENTS.md is a real file (link it to $REPO/AGENTS.md to share instructions)"
    fi
  fi
  if [[ "$LINK_CODEX" -eq 1 ]]; then
    n="$(link_each_skill "$CODEX_DIR/skills")"
    STATUS_codex="$codex_rules; $n/$TOTAL skill(s) in $CODEX_DIR/skills; $SHARED_STATUS"
  else
    STATUS_codex="$codex_rules; skills native via $SHARED_STATUS"
  fi
fi

# Codex workbench (opt-in, as it lives outside any agent's config folder): the
# folder becomes a link to julia-sciml/codex/. A real folder already there is
# moved aside to <folder>.backup-<timestamp>, never deleted.
WB_STATUS=""
if [[ -n "$CODEX_WB" ]]; then
  wb_src="$REPO/julia-sciml/codex"
  if [[ ! -d "$wb_src" ]]; then
    WB_STATUS="workbench skipped (no $wb_src)"
  else
    if [[ -d "$CODEX_WB" && ! -L "$CODEX_WB" ]]; then
      wb_backup="$CODEX_WB.backup-$(date +%Y%m%d-%H%M%S)"
      mv "$CODEX_WB" "$wb_backup"
      warn "moved the copied workbench $CODEX_WB to $wb_backup"
    fi
    mkdir -p "$(dirname "$CODEX_WB")"
    if link_into_place "$wb_src" "$CODEX_WB"; then
      WB_STATUS="workbench $CODEX_WB -> $wb_src"
    else
      WB_STATUS="workbench skipped ($CODEX_WB is in the way)"
    fi
  fi
fi

# Antigravity: the julia-sciml plugin is a real folder whose entries link to
# julia-sciml/antigravity/ here, so its manifest, hooks, MCP server, rules and
# skills all come from this repository. (A real folder, not one link, because
# Antigravity may not follow a symlinked plugin folder.) An existing copied
# plugin is moved to plugin-backups/, never deleted.
AGY_PLUGIN_SRC="$REPO/julia-sciml/antigravity"
if wants agy && [[ -f "$AGY_PLUGIN_SRC/plugin.json" ]]; then
  dest="$AGY_DIR/plugins/julia-sciml"
  if [[ -L "$dest" ]]; then rm "$dest"; fi
  if [[ -d "$dest" ]]; then
    copied=0
    for entry in "$dest"/* "$dest"/.[!.]*; do
      [[ -e "$entry" || -L "$entry" ]] || continue
      if [[ ! -L "$entry" ]]; then copied=1; break; fi
    done
    if [[ "$copied" -eq 1 ]]; then
      backup="$AGY_DIR/plugin-backups/julia-sciml-$(date +%Y%m%d-%H%M%S)"
      mkdir -p "$AGY_DIR/plugin-backups"
      mv "$dest" "$backup"
      warn "moved the copied julia-sciml plugin to $backup"
    fi
  fi
  mkdir -p "$dest"
  for entry in "$dest"/*; do
    if [[ -L "$entry" && ! -e "$entry" ]]; then rm "$entry"; fi
  done
  agy_plugin_links=0
  for entry in "$AGY_PLUGIN_SRC"/*; do
    if link_into_place "$entry" "$dest/$(basename "$entry")"; then agy_plugin_links=$((agy_plugin_links + 1)); fi
  done
  AGY_PLUGIN_STATUS="julia-sciml plugin: $agy_plugin_links link(s)"
fi

# Antigravity: its global rules file ~/.gemini/GEMINI.md is a link to this
# repository's AGENTS.md (the shared instructions); a real file is left alone.
if wants agy && [[ -f "$REPO/AGENTS.md" ]]; then
  if link_into_place "$REPO/AGENTS.md" "$(dirname "$AGY_DIR")/GEMINI.md"; then
    AGY_RULES_STATUS="GEMINI.md -> AGENTS.md"
  else
    AGY_RULES_STATUS="GEMINI.md is a real file (link it to $REPO/AGENTS.md to share instructions)"
  fi
fi

# Antigravity: check that its skills.json lists ~/.agents/skills, and replace
# plugin-bundled copies of these skills with links so there is one source of truth.
if wants agy; then
  json="$AGY_DIR/skills.json"
  if [[ -f "$json" ]] && grep -qE '~/\.agents/skills|/\.agents/skills' "$json"; then
    agy_json="skills.json OK"
  else
    agy_json="WARN (add ~/.agents/skills to $json)"
  fi
  plugin_links=0
  for plugin_skill in "$AGY_DIR/plugins"/*/skills/*; do
    [[ -e "$plugin_skill" || -L "$plugin_skill" ]] || continue
    name="$(basename "$plugin_skill")"
    [[ -f "$CANON/$name/SKILL.md" ]] || continue
    # Already this repository's skill (possibly via a relative link inside the repo): leave it.
    if [[ -d "$plugin_skill" && "$(cd "$plugin_skill" && pwd -P)" == "$CANON/$name" ]]; then
      plugin_links=$((plugin_links + 1)); continue
    fi
    if [[ ! -L "$plugin_skill" || "$(readlink "$plugin_skill")" != "$CANON/$name" ]]; then
      rm -rf "$plugin_skill"
      ln -s "$CANON/$name" "$plugin_skill"
    fi
    plugin_links=$((plugin_links + 1))
  done
  STATUS_agy="$agy_json; ${AGY_RULES_STATUS:-GEMINI.md: skipped}; $plugin_links plugin skill link(s); ${AGY_PLUGIN_STATUS:-julia-sciml plugin: skipped}; $SHARED_STATUS"
fi

# Repository hook: point core.hooksPath at the tracked .githooks/ folder so the
# clean-commits check runs on every commit. Never override a setting the user
# chose, and never silently disable hooks they keep in .git/hooks.
HOOK_STATUS="skipped (no .githooks/ folder)"
if [[ -d "$REPO/.githooks" ]]; then
  if ! command -v git > /dev/null 2>&1; then
    HOOK_STATUS="skipped (git not installed)"
  elif ! top="$(git -C "$REPO" rev-parse --show-toplevel 2> /dev/null)" \
       || [[ "$(cd "$top" && pwd -P)" != "$REPO" ]]; then
    HOOK_STATUS="skipped (not a git clone)"
  else
    current="$(git -C "$REPO" config --local --get core.hooksPath || true)"
    own_hooks=""
    hooks_dir="$(cd "$REPO" && git rev-parse --git-path hooks)"
    [[ "$hooks_dir" == /* ]] || hooks_dir="$REPO/$hooks_dir"
    for h in "$hooks_dir"/*; do
      if [[ -f "$h" && -x "$h" && "$h" != *.sample ]]; then own_hooks="$own_hooks $(basename "$h")"; fi
    done
    if [[ "$current" == ".githooks" ]]; then
      HOOK_STATUS="commit-msg hook enabled"
    elif [[ -n "$current" ]]; then
      warn "core.hooksPath is already '$current'; not changing it (use .githooks to enable the commit-msg hook)"
      HOOK_STATUS="skipped (core.hooksPath is '$current')"
    elif [[ -n "$own_hooks" ]]; then
      warn "your own hooks in $hooks_dir (${own_hooks# }) would stop running; not enabling .githooks"
      HOOK_STATUS="skipped (existing hooks in .git/hooks)"
    else
      git -C "$REPO" config --local core.hooksPath .githooks
      HOOK_STATUS="commit-msg hook enabled (core.hooksPath=.githooks)"
    fi
  fi
fi

echo "Repository: $REPO ($TOTAL skills)"
echo "Git hook:   $HOOK_STATUS"
if [[ -n "$WB_STATUS" ]]; then echo "Codex:      $WB_STATUS"; fi
echo "-------------------------------------------------------------"
status_of() {
  case "$1" in
    claude) echo "$STATUS_claude" ;;
    cursor) echo "$STATUS_cursor" ;;
    codex)  echo "$STATUS_codex" ;;
    agy)    echo "$STATUS_agy" ;;
  esac
}
for a in $ALL_AGENTS; do
  if wants "$a"; then
    printf "  %-7s %s\n" "$a" "$(status_of "$a")"
  else
    printf "  %-7s %s\n" "$a" "not installed ($(config_dir "$a") not found); skipped"
  fi
done
if [[ -z "${TARGETS// /}" ]]; then
  echo
  echo "No agents found. Run an agent once so it creates its config folder, or name it: --agents claude"
fi
