---
name: pluto-mobile-lab
description: >-
  Author, launch, control, and export reactive Pluto.jl notebooks on Termux and
  Android browsers using the local Pluto installation. Use when creating
  interactive SciML or quantitative finance notebooks, adding PlutoUI controls,
  or managing the Pluto server in tmux.
---

# Pluto Mobile Lab

`Pluto.jl` is installed in the global Julia 1.13 environment (`~/.julia/environments/v1.13`). Use [scripts/pluto-ctl.sh](./scripts/pluto-ctl.sh) to manage the local server in `tmux` and scaffold valid Pluto notebooks under `~/research/`.

## Server Lifecycle Management

1. **Start Pluto** (loopback-only by default, with `tmux` + `termux-wake-lock` + mobile heap cap):
   ```bash
   ~/.agents/skills/pluto-mobile-lab/scripts/pluto-ctl.sh start --dir ~/research --port 1234
   ```
2. **Check status & connection URL**:
   ```bash
   ~/.agents/skills/pluto-mobile-lab/scripts/pluto-ctl.sh status
   ```
3. **Open in Android browser**:
   ```bash
   ~/.agents/skills/pluto-mobile-lab/scripts/pluto-ctl.sh open --port 1234
   ```
4. **Stop Pluto cleanly** when finished to free mobile RAM (~400–800 MiB) and release wake-lock:
   ```bash
   ~/.agents/skills/pluto-mobile-lab/scripts/pluto-ctl.sh stop
   ```
   - Never expose Pluto to LAN (`--host 0.0.0.0 --allow-lan`) unless explicitly requested, because Pluto notebooks execute arbitrary Julia code in the browser session.

## Authoring Valid Pluto Notebooks

- Scaffold a new notebook with `./scripts/pluto-ctl.sh new-notebook <path.jl> --title "..." --template <sciml|quant|blank>`.
- When writing or editing Pluto `.jl` files directly, preserve Pluto's exact format:
  1. Header line: `### A Pluto.jl notebook ###`
  2. Every cell begins with `# ╔═╡ <uuid4>` (each cell MUST have a unique UUID4).
  3. Each cell should contain **one top-level expression** (or wrap multiple statements in `begin ... end`).
  4. Never mutate global variables or arrays across different cells (Pluto's reactive DAG expects pure functional dependencies).
  5. End the file with `# ╔═╡ Cell order:` listing `# ╠═<uuid>` (code) or `# ╟─<uuid>` (markdown/hidden) for every cell.
- **Reproducibility**: Either include a `using Pkg; Pkg.activate(...)` cell or let Pluto manage its embedded `# ╔═╡ 00000000-...` `Project.toml` / `Manifest.toml` cells. For mobile speed, prefer activating a lightweight local project (`~/research/<topic>`) when heavy packages are shared across scripts and notebooks.
- **Interactivity**: Use `PlutoUI` (`Slider`, `Select`, `CheckBox`) with `@bind param Slider(...)` for exploring ODE parameters, risk limits, or DCF discount-rate sliders on mobile screens.

## Verification

- Verify generated notebooks load cleanly by checking the header (`### A Pluto.jl notebook ###`), matching UUIDs between cell bodies and `Cell order:`, and running `julia -e 'include("<path>")'` or opening in Pluto.
- Use `./scripts/pluto-ctl.sh status` after `start` or `stop` to confirm the `pluto-lab` tmux session state.
