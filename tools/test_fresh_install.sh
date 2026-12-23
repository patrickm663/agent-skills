#!/usr/bin/env bash
# Simulate fresh installs of this repository under a throwaway $HOME and check
# that sync-skills.sh wires everything up. Run with: bash tools/test_fresh_install.sh
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/fresh-install.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

FAILS=0
fail() { echo "FAIL  $1"; FAILS=$((FAILS + 1)); }
pass() { echo "ok    $1"; }

# Copy the working tree as a clone would see it (tracked and untracked files,
# minus anything ignored), so the test reflects uncommitted edits too.
copy_repo() {
  local dest="$1"
  mkdir -p "$dest"
  (cd "$REPO" && git ls-files -z --cached --others --exclude-standard) |
    (cd "$REPO" && xargs -0 tar -cf -) | (cd "$dest" && tar -xf -)
}

check_install() {
  local label="$1" home="$2" repo="$3"
  local expected linked
  expected="$(find "$repo/skills" -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l | tr -d ' ')"

  if ! HOME="$home" bash "$repo/sync-skills.sh" > "$WORK/$label.log" 2>&1; then
    fail "$label: sync-skills.sh exited non-zero"; tail -n 40 "$WORK/$label.log"; return
  fi
  linked=0
  for link in "$home/.claude/skills"/*; do
    [[ -L "$link" && -f "$link/SKILL.md" ]] && linked=$((linked + 1))
  done
  [[ "$linked" -eq "$expected" ]] && pass "$label: $linked/$expected skills linked for Claude Code" \
    || fail "$label: $linked/$expected skills linked for Claude Code"
  [[ -f "$home/.claude/julia-sciml/rules/AGENTS.md" ]] && pass "$label: julia-sciml harness linked" \
    || fail "$label: julia-sciml harness not linked"
  [[ -f "$home/.claude/agents/julia-reviewer.md" ]] && pass "$label: julia-reviewer subagent linked" \
    || fail "$label: julia-reviewer subagent not linked"
  [[ -f "$home/.cursor/skills/$(basename "$(find "$repo/skills" -mindepth 1 -maxdepth 1 -type d | head -n 1)")/SKILL.md" ]] \
    && pass "$label: Cursor skills folder resolves" || fail "$label: Cursor skills folder does not resolve"
  [[ -d "$home/.agents/skills" ]] && pass "$label: ~/.agents/skills resolves" \
    || fail "$label: ~/.agents/skills missing"
  if HOME="$home" bash "$repo/sync-skills.sh" > /dev/null 2>&1; then pass "$label: rerun is idempotent"
  else fail "$label: rerun failed"; fi
}

# 1. The documented layout: repository cloned to ~/.agents on a clean machine.
H1="$WORK/home-standard"; mkdir -p "$H1"; copy_repo "$H1/.agents"
check_install "standard" "$H1" "$H1/.agents"

# 2. Cloned elsewhere because ~/.agents already existed (created by another agent).
H2="$WORK/home-elsewhere"; mkdir -p "$H2/.agents/.system"; copy_repo "$H2/agent-skills"
check_install "elsewhere" "$H2" "$H2/agent-skills"
[[ -L "$H2/.agents/skills" ]] && pass "elsewhere: ~/.agents/skills symlinked to the clone" \
  || fail "elsewhere: ~/.agents/skills not symlinked"

echo
if [[ "$FAILS" -eq 0 ]]; then echo "All fresh-install checks passed"; else echo "$FAILS check(s) failed"; exit 1; fi
