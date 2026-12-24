# Termux workspace preferences

Consider the principles in `~/.agents/ZEN.md` when exercising judgement. They are advisory and may be departed from when circumstances warrant it.

- Save the final image from any chat image generation or edit to `/data/data/com.termux/files/home/chat-images/` by default, including one-off previews. Create the folder if needed.
- Copy the generated file to the folder with a descriptive, unique filename. Include the saved file path in the final response so it can be opened from Termux. Follow a different destination if the user specifies one.
- For the image workshop, use `~/chat-images/WORKSHOP.md` for the workflow, `~/chat-images/draft.md` for the working prompt, and `~/chat-images/prompts/` for saved prompts.
- Use the built-in chat image generator for this workflow. When asked to workshop a prompt, update the draft and wait for a generation request before generating. Use attached references or image paths supplied by the user. Save a reusable preset when the user asks to save a prompt.
- For a request invoking the image workshop skill, load `~/chat-images/.agents/skills/image-workshop/SKILL.md`.
- Use `tectonic` (already installed and cached in `~/.cache/Tectonic/`) as the default LaTeX-to-PDF compiler on Termux instead of installing multi-GB `texlive-installer` packages.
- When drafting research papers in LaTeX, use a neat, self-contained arXiv preprint style (Palatino/`mathpazo`, `microtype`, `booktabs`, `fancyhdr`, rule-framed title block, muted navy `hyperref`, embedded `thebibliography`, zero external `.sty` files) and compile to PDF with `tectonic`.

## Shell and logging

- Use quiet flags for downloads and dependency operations when available. Redirect progress bars, precompilation output and training logs to a task-specific log file. On failure, inspect the last 40 lines or search for relevant errors with `rg`.
- For Julia package operations, pass a log file as `io` where supported. Report scalar summaries, dimensions, return codes or small previews when inspecting Julia models. Save diagnostic plots as files.

## Writing

- Use South African or British English in authored documents, reports, READMEs and papers. Preserve exact code identifiers and proper nouns.
- Favour clear, well-paced paragraphs in long-form technical writing.
