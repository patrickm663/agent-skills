# Shared agent instructions

These instructions apply to every coding agent on this machine. Claude Code imports this file through `~/.claude/CLAUDE.md` (a link to `config/claude/CLAUDE.md` here), while `~/.gemini/GEMINI.md` (Antigravity) and `~/.codex/AGENTS.md` (Codex) are links to it. `bash ~/.agents/sync-skills.sh` sets up those links. Edit it here, in the agent-skills repository, rather than through those paths.

For Julia and SciML work, follow `~/.agents/julia-sciml/rules/AGENTS.md`. Claude Code imports those rules and Antigravity loads them through its julia-sciml plugin; other agents should read them before starting.

Consider the principles in `~/.agents/ZEN.md` when exercising judgement. They are advisory and may be departed from when circumstances warrant it.

## The Zen of Agents

*Principles to guide judgement. Depart from them when good judgement demands it.*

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

## Preserving research intent

Before committing time or compute to an experiment, identify the user's central question, what must stay fixed and what evidence would answer it. Check the proposed change against that question. If two plausible readings would test different hypotheses, clarify the distinction before running the more expensive experiment. Keep exploratory alternatives separate from the main contribution.

For example, when recovering a learnt term from a universal differential equation, keep the fitted mechanistic structure fixed. Compare the recovered function directly with the neural output, then substitute it into the same equation and compare trajectories. Changing the mechanism tests a different hypothesis.

## Workspace (Termux phone and Arch laptop)

- The Termux phone is CPU-only with limited RAM; the Arch laptop has an NVIDIA GPU with 4 GB of VRAM. Use the GPU for work that fits in 4 GB (small networks, modest batch sizes) and fall back to the CPU otherwise.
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
- On the Termux phone, Android throttles Termux in the background (for example with the screen off): one benchmark got 8.5 minutes of CPU in 47 minutes. For any run expected to take more than about 10 minutes, run `termux-wake-lock` before starting it and `termux-wake-unlock` when it ends, including when it fails. The Arch laptop needs neither.

## Writing

- Use South African or British English (`modelling`, `normalised`, `regularisation`, `behaviour`, `optimisation`, `judgement`) in authored documents, reports, READMEs and papers, preserving exact code identifiers and proper nouns.
- In long-form technical writing (papers, memos, READMEs), favour clear, discursive, well-paced paragraphs over terse telegraphic phrasing.

## Skills repository (`~/.agents`)

- `~/.agents` is the local clone of `patrickm663/agent-skills` and the single source of truth for skills, this file, `ZEN.md` and the Julia/SciML harness. Edit files there, never the copies or links installed in an agent's config folder, and run `bash ~/.agents/sync-skills.sh` after adding a skill.
- After editing skills under `~/.agents/skills/` (including approved `/learn` proposals), remove any stray `__pycache__`/`.pyc` files under `~/.agents/skills/`, run `python3 -B ~/.agents/tools/skills.py check` and `python3 -B ~/.agents/tools/skills.py readme --check` (regenerating `README.md` via `python3 -B ~/.agents/tools/skills.py readme` if skill names or descriptions changed), commit atomically per skill following `clean-commits` (`Type(scope): subject`, body lines at most 72 characters), validate with `python3 -B ~/.agents/skills/clean-commits/scripts/check_commit_msg.py --range origin/main..HEAD`, and push to `origin main`.
