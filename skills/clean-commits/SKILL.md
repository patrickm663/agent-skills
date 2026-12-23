---
name: clean-commits
description: >-
  Write clean, atomic git commits with typed messages in the form
  "Type: subject" (for example "Feat: add agent detection" or
  "Fix(sync): keep real folders intact"), split unrelated changes into
  separate commits, and check messages with a bundled validator or commit-msg
  hook. Use this skill whenever you are about to run git commit, amend or
  reword commits, squash or tidy history before a push, write a pull-request
  title, or when the user mentions commit messages, clean history, Feat/Fix
  prefixes or conventional commits, in any repository.
---

# Clean commits

A clean history lets someone run `git log --oneline` and understand what changed and why without opening a single diff. That means every commit does one thing, and its first line says what kind of thing and what it was.

Committing is still something you do only when the user has asked for it. This skill describes how to commit well, not when.

## Message format

```text
Type: subject in the imperative, at most 72 characters

Optional body, wrapped at 72 columns, explaining why the change was
needed and anything a reviewer would not see from the diff alone.

Optional-Trailer: value
```

The header is `Type: subject`, or `Type(scope): subject` when a scope helps. Append `!` after the type or scope (`Feat!: …`) for a breaking change, and say what breaks in the body.

| Type | Use it for |
| --- | --- |
| `Feat` | a new capability for users of the code |
| `Fix` | a bug fix |
| `Docs` | documentation only (README, comments, guides) |
| `Refactor` | restructuring with no change in behaviour |
| `Perf` | a change made for speed or memory |
| `Test` | adding or correcting tests only |
| `Build` | build system, packaging or dependencies |
| `CI` | continuous-integration configuration |
| `Style` | formatting or whitespace, with no change in meaning |
| `Chore` | housekeeping that fits nowhere else (renames, ignore files, tidy-ups) |
| `Revert` | undoing an earlier commit; name it in the subject and give its hash in the body |

Pick the type from the effect of the change, not the files touched. A bug fixed by editing the README is still `Fix` if the README was wrong instructions; a test added to cover a fix belongs in the `Fix` commit with the code.

### Subject

- Write it as an instruction: "add", "fix", "remove", not "added" or "adds". It should complete the sentence "If applied, this commit will …".
- Start with a lowercase word unless it is a proper noun or code identifier (`Fix: handle CLAUDE_CONFIG_DIR override`).
- Leave off the trailing full stop, and keep the whole header within 72 characters so it is not truncated in `git log`, GitHub or terminal UIs.
- Name the thing that changed specifically. "Fix: bug" or "Chore: updates" tells the reader nothing.
- Follow the user's spelling conventions (for example British English) in subjects and bodies; keep code identifiers exact.

### Body

Add a body whenever the reason is not obvious from the header. Explain the problem, why this approach, and any side effects or follow-ups; the diff already shows what changed. Wrap at 72 columns. Put trailers (`Co-Authored-By:`, `Refs:`) last, after a blank line, including any attribution lines the environment asks for.

### Examples

```text
Feat: add clean-commits skill
Fix(sync): leave real folders in ~/.claude/skills untouched
Docs: explain --agents option in installation guide
Refactor: extract link_into_place helper
CI: run fresh-install test on macOS bash 3.2
Chore: ignore Python bytecode caches
Feat!: drop support for Python 3.8
Revert: "Perf: cache skill frontmatter"
```

| Instead of | Write |
| --- | --- |
| `Updated README and fixed script` | two commits: `Docs: …` and `Fix: …` |
| `fix: Fixed the sync script.` | `Fix: keep sync script working without ~/.agents` |
| `Feat: Initial commit` | `Feat: add agent skills library` |
| `WIP` | finish the change, or squash it before pushing |

## Keeping commits atomic

One commit is one logical change that could be reverted on its own without breaking anything else. Before committing:

1. Run `git status` and `git diff` and sort the changes into logical groups. Unrelated edits (a bug fix and a README rewrite, say) become separate commits.
2. Stage each group deliberately with `git add <paths>`. If two groups share a file, stage only the relevant hunks: interactive `git add -p` is fine in a terminal you control, and where interactive commands are unavailable write the hunk to a patch and use `git apply --cached <patch>`.
3. Check what is staged with `git diff --cached --stat` before each commit, so nothing rides along by accident.
4. Each commit should leave the project working: tests and linters pass at every step, which keeps `git bisect` useful.
5. Leave out build artefacts, logs, caches, credentials and editor files; fix `.gitignore` in a separate `Chore` commit if they keep appearing.

Order the commits so that each builds on the last, for example refactor first, then the feature that relies on it, then its documentation if the docs are large enough to stand alone. Small docs updates that describe a feature can travel with the feature.

## Tidying before a push

Commits that have not been pushed can be reshaped freely: amend the last one with `git commit --amend`, fold fix-ups into their parent with `git commit --fixup <hash>` followed by `git rebase --autosquash <base>`, and reword messages as needed. Where interactive rebase is unavailable, `git reset --soft <base>` followed by fresh, staged-by-group commits achieves the same result.

History that has already been pushed is shared. Rewriting it needs a force-push, so ask the user first, and use `git push --force-with-lease` rather than `--force` so you cannot overwrite work you have not seen.

## Validating messages

`scripts/check_commit_msg.py` (Python standard library only) checks messages against these rules:

```bash
python3 <skill-dir>/scripts/check_commit_msg.py --message "Feat: add x"   # one message
python3 <skill-dir>/scripts/check_commit_msg.py --range origin/main..HEAD # commits about to be pushed
python3 <skill-dir>/scripts/check_commit_msg.py .git/COMMIT_EDITMSG       # a message file (hook mode)
```

It exits non-zero and explains each problem when a header does not match. Merge commits, `fixup!`/`squash!` commits and git's automatic revert headers are allowed through, since they are rewritten or generated by git.

To enforce the format in a repository, install it as that repository's `commit-msg` hook:

```bash
python3 <skill-dir>/scripts/check_commit_msg.py --install-hook
```

This writes `.git/hooks/commit-msg` in the current repository, refusing to overwrite an existing hook. Offer it rather than installing it unasked, because hooks change how the user's own commits behave.

Files in `.git/hooks` are not versioned, so that hook protects only the clone it was installed in. To share it with everyone who works on a repository, commit a small hook under `.githooks/` that calls a checker kept in the repository, and enable it per clone with `git config core.hooksPath .githooks`:

```sh
#!/bin/sh
root="$(git rev-parse --show-toplevel)" || exit 1
exec python3 "$root/path/to/check_commit_msg.py" "$1"
```

`#!/bin/sh` is the portable choice for hooks: it exists on Linux, macOS and Android (including Termux), whereas `/usr/bin/env` does not exist on Termux unless `termux-exec` is active.

When reviewing a branch before pushing, run the `--range` form and reword any commit it flags.
