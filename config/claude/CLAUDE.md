# Claude Code global instructions

@~/.agents/AGENTS.md

## Context management

When compacting or handing off, preserve the user's goal, explicit limits,
corrections and unfinished work. Label your proposals separately. On
resuming, prefer the user's messages over a conflicting summary. Ask a
focused question if a missing detail would change the outcome.

Filter Bash output before it enters context. For long runs, keep the log
on disk and return only the status and relevant diagnostics.

## Julia & SciML

@~/.agents/julia-sciml/rules/AGENTS.md
