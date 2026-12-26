#!/usr/bin/env bash
# Simulate fresh installs of this repository under throwaway home folders and
# check that sync-skills.sh wires up only what is there, and nothing else.
# Run with: bash tools/test_fresh_install.sh   (bash 3.2 or newer)
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
# Run the sync script with the same bash that runs this test, so CI can pin
# an old one (macOS /bin/bash is 3.2) even when a newer bash is first on PATH.
BASH_BIN="$BASH"; export BASH_BIN
WORK="$(mktemp -d "${TMPDIR:-/tmp}/fresh-install.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

FAILS=0
check() {  # check "description" command...
  local what="$1"; shift
  if "$@"; then echo "ok    $what"; else echo "FAIL  $what"; FAILS=$((FAILS + 1)); fi
}
absent() { [[ ! -e "$1" && ! -L "$1" ]]; }
linked_skills() {  # number of resolving skill links in a folder
  local n=0 link
  for link in "$1"/*; do
    if [[ -L "$link" && -f "$link/SKILL.md" ]]; then n=$((n + 1)); fi
  done
  echo "$n"
}

# Copy the working tree as a clone would see it (tracked and untracked files,
# minus anything ignored), so the test also covers uncommitted edits.
copy_repo() {
  mkdir -p "$1"
  (cd "$REPO" && git ls-files -z --cached --others --exclude-standard | xargs -0 tar -cf -) | (cd "$1" && tar -xf -)
}
EXPECTED="$(cd "$REPO" && git ls-files --cached --others --exclude-standard 'skills/*/SKILL.md' | wc -l | tr -d ' ')"

# sync HOME REPO [args...]: run the script with a clean environment.
sync() {
  local home="$1" repo="$2"; shift 2
  env -u CLAUDE_CONFIG_DIR -u CODEX_HOME HOME="$home" "$BASH_BIN" "$repo/sync-skills.sh" "$@" > "$WORK/last.log" 2>&1 \
    || { echo "      sync-skills.sh failed:"; tail -n 40 "$WORK/last.log"; return 1; }
}

echo "== 1. clean machine, no agents installed"
H="$WORK/h1"; copy_repo "$H/.agents"
check "script succeeds" sync "$H" "$H/.agents"
check "does not create ~/.claude" absent "$H/.claude"
check "does not create ~/.cursor" absent "$H/.cursor"
check "does not create ~/.codex" absent "$H/.codex"
check "does not create ~/.gemini" absent "$H/.gemini"
check "says no agents were found" grep -q "No agents found" "$WORK/last.log"

echo "== 2. only Claude Code installed"
H="$WORK/h2"; copy_repo "$H/.agents"; mkdir -p "$H/.claude"
check "script succeeds" sync "$H" "$H/.agents"
check "links all $EXPECTED skills" [ "$(linked_skills "$H/.claude/skills")" -eq "$EXPECTED" ]
check "links julia-sciml harness" test -f "$H/.claude/julia-sciml/rules/AGENTS.md"
check "links julia-reviewer subagent" test -f "$H/.claude/agents/julia-reviewer.md"
check "does not create ~/.cursor" absent "$H/.cursor"
check "does not create ~/.codex" absent "$H/.codex"
check "rerun succeeds (idempotent)" sync "$H" "$H/.agents"
check "rerun keeps $EXPECTED skills" [ "$(linked_skills "$H/.claude/skills")" -eq "$EXPECTED" ]

echo "== 3. all agents installed, repo cloned outside ~/.agents"
H="$WORK/h3"; copy_repo "$H/src/agent-skills"
mkdir -p "$H/.claude" "$H/.cursor" "$H/.codex" "$H/.gemini/config" "$H/.agents/.system"
check "script succeeds" sync "$H" "$H/src/agent-skills"
for dest in .cursor/rules/agent-skills.mdc .claude/rules/agent-skills.md .codex/AGENTS.md .gemini/config/rules/agent-skills.md; do
  check "$dest shares global instructions" test "$H/$dest" -ef "$H/src/agent-skills/AGENTS.md"
done
check "Zen resolves outside the default checkout" test "$H/.agents/ZEN.md" -ef "$H/src/agent-skills/ZEN.md"
check "Claude Code gets all skills" [ "$(linked_skills "$H/.claude/skills")" -eq "$EXPECTED" ]
check "Cursor rule is always enabled" grep -qx 'alwaysApply: true' "$H/.cursor/rules/agent-skills.mdc"
check "Cursor skills folder is a link to the repo" test -L "$H/.cursor/skills"
check "~/.agents/skills links to the repo (Codex, agy)" test -L "$H/.agents/skills"
check "existing ~/.agents content untouched" test -d "$H/.agents/.system"
check "--link-codex links into ~/.codex/skills" sync "$H" "$H/src/agent-skills" --link-codex
check "Codex gets all skills" [ "$(linked_skills "$H/.codex/skills")" -eq "$EXPECTED" ]

echo "== 4. CLAUDE_CONFIG_DIR override"
H="$WORK/h4"; copy_repo "$H/.agents"; mkdir -p "$H/custom-claude"
check "script succeeds" "$BASH_BIN" -c 'env HOME="$1" CLAUDE_CONFIG_DIR="$1/custom-claude" "$BASH_BIN" "$1/.agents/sync-skills.sh" >/dev/null 2>&1' _ "$H"
check "skills land in \$CLAUDE_CONFIG_DIR/skills" [ "$(linked_skills "$H/custom-claude/skills")" -eq "$EXPECTED" ]
check "custom Claude rules" test "$H/custom-claude/rules/agent-skills.md" -ef "$H/.agents/AGENTS.md"
check "default ~/.claude not created" absent "$H/.claude"

echo "== 5. real folder in the way"
H="$WORK/h5"; copy_repo "$H/.agents"
first="$(basename "$(dirname "$(cd "$H/.agents" && ls skills/*/SKILL.md | head -n 1)")")"
mkdir -p "$H/.claude/skills/$first" && echo mine > "$H/.claude/skills/$first/keep.txt"
check "script still succeeds" sync "$H" "$H/.agents"
check "user's own folder is left alone" test -f "$H/.claude/skills/$first/keep.txt"
check "conflict is reported" grep -q "left alone" "$WORK/last.log"
check "other skills still linked" [ "$(linked_skills "$H/.claude/skills")" -eq $((EXPECTED - 1)) ]

echo "== 6. --agents forces a choice"
H="$WORK/h6"; copy_repo "$H/.agents"
check "--agents claude succeeds" sync "$H" "$H/.agents" --agents claude
check "creates Claude Code's skills folder" [ "$(linked_skills "$H/.claude/skills")" -eq "$EXPECTED" ]
check "Codex guidance skipped" absent "$H/.codex/AGENTS.md"
check "Antigravity guidance skipped" absent "$H/.gemini/config/rules/agent-skills.md"
mkdir -p "$H/.codex"
echo personal > "$H/.codex/AGENTS.md"
check "sync with personal instructions" sync "$H" "$H/.agents" --agents codex
check "personal instructions retained" grep -qx personal "$H/.codex/AGENTS.md"
check "leaves other agents alone" absent "$H/.cursor"
check "rejects an unknown agent" "$BASH_BIN" -c '! env HOME="$1" "$BASH_BIN" "$1/.agents/sync-skills.sh" --agents nope >/dev/null 2>&1' _ "$H"

echo "== 7. commit-msg hook"
hooks_path() { git -C "$1" config --local --get core.hooksPath || true; }
H="$WORK/h7a"; copy_repo "$H/.agents"
check "not a git clone: script succeeds" sync "$H" "$H/.agents"
check "not a git clone: hook step skipped" grep -q "skipped (not a git clone)" "$WORK/last.log"
H="$WORK/h7b"; copy_repo "$H/.agents"; git -C "$H/.agents" init -q
check "fresh clone: script succeeds" sync "$H" "$H/.agents"
check "fresh clone: core.hooksPath set to .githooks" [ "$(hooks_path "$H/.agents")" = ".githooks" ]
check "fresh clone: rerun keeps it" sync "$H" "$H/.agents"
H="$WORK/h7c"; copy_repo "$H/.agents"; git -C "$H/.agents" init -q
git -C "$H/.agents" config core.hooksPath my-hooks
check "custom hooksPath: script succeeds" sync "$H" "$H/.agents"
check "custom hooksPath: left as it was" [ "$(hooks_path "$H/.agents")" = "my-hooks" ]
check "custom hooksPath: reported" grep -q "core.hooksPath is already 'my-hooks'" "$WORK/last.log"
H="$WORK/h7d"; copy_repo "$H/.agents"; git -C "$H/.agents" init -q
printf '#!/bin/sh\nexit 0\n' > "$H/.agents/.git/hooks/pre-commit"; chmod +x "$H/.agents/.git/hooks/pre-commit"
check "own hooks: script succeeds" sync "$H" "$H/.agents"
check "own hooks: core.hooksPath not set" [ -z "$(hooks_path "$H/.agents")" ]
check "own hooks: reported" grep -q "pre-commit" "$WORK/last.log"

echo
if [[ "$FAILS" -eq 0 ]]; then echo "All fresh-install checks passed"; else echo "$FAILS check(s) failed"; exit 1; fi
