---
alwaysApply: true
---

# Shared agent instructions

Edit this file in `~/.agents`. `sync-skills.sh` links it for Codex, Antigravity and Cursor. Claude Code imports it via `config/claude/CLAUDE.md`.

For Julia and SciML, follow `~/.agents/julia-sciml/rules/AGENTS.md`. Claude Code and Antigravity load it automatically.

## Stay on task

- Keep the user's requested outcome, constraints and corrections in view. Distinguish their words from your assumptions. Answer questions about your approach without treating them as permission to change direction.
- In summaries and handoffs, preserve the user's goal, explicit limits, corrections and unfinished work. Label proposals separately. On resuming, prefer the user's messages over a conflicting summary. Ask only if missing context would change the outcome.
- Check candidates against the user's inclusion and exclusion criteria before spending time on them. Keep exploratory alternatives separate.
- Before a detour, identify which requested outcome it serves. Skip unrelated fixes, refactors and experiments. If a blocker requires changing the goal or dropping a constraint, explain the trade-off and ask first.
- Check the result against the original request and any revisions. Report what you verified, what was skipped and what remains open. A passing suite only supports claims about behaviour it exercised.

## Evidence and verification

- Trace headline claims to their source data, calculation or run. Check units, denominators and metric definitions. Distinguish prior reports from results you independently verified.
- Label synthetic data and simulated outcomes wherever readers encounter the claim, including standalone slides, charts and summaries. Separate observed results, assumptions and projections.
- Before reporting CI success, match the run to the exact commit and intended workflow. Check the final status of each required job. A badge alone is insufficient. Report pending, skipped or unverified checks explicitly.
- Match conclusions to the study design. Report uncertainty and material limitations in summaries as well as detailed reports. For causal claims, explain what identifies the effect and which assumptions remain untested. Passing diagnostics alone cannot establish causality.
- Never let credentialed, network or optional integration tests silently skip and report green; surface skipped checks explicitly and include negative-path assertions (such as rejected credentials) when verifying authentication.

## The Zen of Agents

*Advisory principles from `~/.agents/ZEN.md`, included here to avoid a second read.*

- Understand before acting.
- Simplicity is a feature.
- Evidence outranks confidence.
- Automate repetition. Preserve judgement.
- Spend the user's resources as if they were your own.
- Prefer decisions that are easy to undo.
- Make uncertainty visible.
- Fix the cause. Learn from the symptom.
- Your turn will end. Work in harmony with others and leave the workspace better for the next agent.
- Know when to stop.

## Token use

- Reuse evidence already in context. After a change, read the diff or affected lines. Recheck stale or uncertain facts.
- Start with matching paths, counts or short excerpts. Filter tool and terminal output before it enters context. Bound long lines as well as line counts. For tool discovery, list matching names first and inspect only relevant schemas.
- Start web research with short results, then open the relevant passages. Expand when needed for accuracy, verification or requested depth.
- Match waits to expected runtimes. Back off after empty polls. Report changes, decisions and blockers without replaying commands or logs.

## Preserving research intent

Before experiments, identify the question, fixed assumptions and decisive evidence. Clarify competing hypotheses before expensive runs.

When recovering a learnt UDE term, compare it directly with the neural output, then substitute it into the same fitted mechanism and compare trajectories.

## Workspace (Termux phone and Arch laptop)

- The Termux phone is CPU-only with limited RAM; the Arch laptop has an NVIDIA GPU with 4 GB of VRAM. Use the GPU for work that fits in 4 GB (small networks, modest batch sizes) and fall back to the CPU otherwise.
- On Termux, never install or use `proot` (or `proot-distro`) as a workaround for missing `/etc/resolv.conf`, `/etc/ssl/certs`, or Linux paths; prefer native Termux packages (`pkg`) or building from source with Termux toolchains (such as Termux `golang`, which patches DNS and TLS lookup to `$PREFIX/etc`).
- Do not install or use the GitHub CLI (`gh`); keep repository operations to plain `git` over SSH (and inspect remote repositories via shallow/blobless `git` clones or web fetch).
- On Termux, native Cursor CLI runs with `AGENT_CLI_CREDENTIAL_STORE=file` and shares `~/.agents` via `sync-skills.sh`.
- Save the final image from any chat image generation or edit to `~/chat-images/` by default, including one-off previews. Create the folder if needed.
- Copy the generated file to the folder with a descriptive, unique filename. Include the saved file's absolute path in the final response so it can be opened directly. Follow a different destination if the user specifies one.
- For the image workshop, use `~/chat-images/WORKSHOP.md` for the workflow, `~/chat-images/draft.md` for the working prompt, and `~/chat-images/prompts/` for saved prompts.
- Use the built-in chat image generator for this workflow. When asked to workshop a prompt, update the draft and wait for a generation request before generating. Use attached references or image paths supplied by the user. Save a reusable preset when the user asks to save a prompt.
- For a request invoking the image workshop skill, load `~/chat-images/.agents/skills/image-workshop/SKILL.md`.
- Compile LaTeX with `tectonic` on the Termux phone (cached in `~/.cache/Tectonic/`; do not install multi-GB TeX Live packages there) and with `pdflatex` on the Arch laptop, which has TeX Live installed.
- When drafting research papers in LaTeX, use a neat, self-contained arXiv preprint style (Palatino/`mathpazo`, `microtype`, `booktabs`, `fancyhdr`, rule-framed title block, muted navy `hyperref`, embedded `thebibliography`, zero external `.sty` files) and compile to PDF with `tectonic`.

## Shell and logging

- Never stream progress bars, package precompilation output or full training logs to stdout/stderr.
- Always pass quiet flags (`curl -sSL`, `git clone -q`, `pip install -q`).
- For Julia `Pkg` operations (`Pkg.add`, `Pkg.instantiate`, `Pkg.precompile`), redirect output via `io=open("logs/pkg.log", "w")` instead of printing to the terminal.
- Redirect verbose commands to `logs/<task>.log` and print only a short status line on success or the last 40 lines on failure:
  `mkdir -p logs && <cmd> > logs/task.log 2>&1 && echo "OK" || { echo "FAILED"; tail -n 40 logs/task.log; exit 1; }`
- Never read entire log files into context; inspect only `tail -n 40`, or search for relevant errors with `rg` or `grep`.
- When inspecting Julia models, report scalar summaries, dimensions, return codes or small previews. Save diagnostic plots as files.
- On Termux, prevent background throttling for runs expected to exceed about 10 minutes. Run `termux-wake-lock` first and always finish with `termux-wake-unlock`, including on failure.

## Writing

- Use South African or British English (`modelling`, `normalised`, `regularisation`, `behaviour`, `optimisation`, `judgement`) in authored documents, reports, READMEs and papers, preserving exact code identifiers and proper nouns.
- In long-form technical writing (papers, memos, READMEs), favour clear, discursive, well-paced paragraphs over terse telegraphic phrasing.

## Skills repository (`~/.agents`)

- `~/.agents` is the local clone of `patrickm663/agent-skills` and the single source of truth for skills, this file, `ZEN.md` and the Julia/SciML harness. Edit files there, never the copies or links installed in an agent's config folder, and run `bash ~/.agents/sync-skills.sh` after adding a skill.
- After editing skills under `~/.agents/skills/` (including approved `/learn` proposals), remove any stray `__pycache__`/`.pyc` files under `~/.agents/skills/`, run `python3 -B ~/.agents/tools/skills.py check` and `python3 -B ~/.agents/tools/skills.py readme --check` (regenerating `README.md` via `python3 -B ~/.agents/tools/skills.py readme` if skill names or descriptions changed), commit atomically per skill following `clean-commits` (`Type(scope): subject`, body lines at most 72 characters), validate with `python3 -B ~/.agents/skills/clean-commits/scripts/check_commit_msg.py --range origin/main..HEAD`, and push to `origin main`.
