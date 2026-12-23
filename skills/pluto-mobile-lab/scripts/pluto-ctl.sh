#!/data/data/com.termux/files/usr/bin/env bash
# Manage a local Pluto.jl server in tmux and scaffold valid Pluto notebooks on Termux.

set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

SESSION_NAME="pluto-lab"
TMP_ROOT="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
LOG_FILE="$TMP_ROOT/pluto-lab.log"

usage() {
  cat <<'EOF'
Usage: pluto-ctl.sh <command> [options]

Commands:
  start [--port 1234] [--host 127.0.0.1] [--allow-lan] [--dir <path>] [--heap 1500M]
  stop
  status
  open [--port 1234]
  new-notebook <path> [--title <title>] [--template sciml|quant|blank]
  -h, --help
EOF
}

validate_port() {
  local p="$1"
  if [[ ! "$p" =~ ^[0-9]+$ ]] || (( p < 1024 || p > 65535 )); then
    echo "Error: port must be an integer between 1024 and 65535 (got '$p')" >&2
    exit 2
  fi
}

cmd_start() {
  local port="1234"
  local host="127.0.0.1"
  local allow_lan=0
  local workdir="$HOME/research"
  local heap="1500M"

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --port) port="$2"; shift 2 ;;
      --host) host="$2"; shift 2 ;;
      --allow-lan) allow_lan=1; shift ;;
      --dir) workdir="$2"; shift 2 ;;
      --heap) heap="$2"; shift 2 ;;
      *) echo "Error: unknown option for start: $1" >&2; exit 2 ;;
    esac
  done

  validate_port "$port"

  if [[ "$host" != "127.0.0.1" && "$host" != "localhost" && "$allow_lan" -ne 1 ]]; then
    echo "Error: non-loopback host '$host' requires --allow-lan for safety" >&2
    exit 2
  fi

  command -v tmux >/dev/null 2>&1 || { echo "Error: tmux is required" >&2; exit 127; }
  command -v julia >/dev/null 2>&1 || { echo "Error: julia not found in PATH" >&2; exit 127; }

  if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Pluto session '$SESSION_NAME' is already running."
    cmd_status
    return 0
  fi

  mkdir -p "$workdir" "$TMP_ROOT"
  : > "$LOG_FILE"

  if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock >/dev/null 2>&1 || true
  fi

  local jl_cmd
  jl_cmd="export PATH=\"$HOME/.local/bin:\$PATH\" JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_NUM_THREADS=2; "
  jl_cmd+="cd $(printf '%q' "$workdir") && "
  jl_cmd+="exec julia --heap-size-hint=$(printf '%q' "$heap") -e "
  jl_cmd+="$(printf '%q' "using Pluto; Pluto.run(host=\"$host\", port=$port, launch_browser=false)")"
  jl_cmd+=" 2>&1 | tee -a $(printf '%q' "$LOG_FILE")"

  tmux new-session -d -s "$SESSION_NAME" "bash -lc $(printf '%q' "$jl_cmd")"
  echo "Started Pluto in tmux session '$SESSION_NAME' (http://$host:$port, dir=$workdir)."
  echo "Log: $LOG_FILE"
  echo "Use 'pluto-ctl.sh status' to inspect startup or 'pluto-ctl.sh open --port $port' to open in browser."
}

cmd_stop() {
  if command -v tmux >/dev/null 2>&1 && tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    tmux kill-session -t "$SESSION_NAME"
    echo "Stopped tmux session '$SESSION_NAME'."
  else
    echo "Pluto tmux session '$SESSION_NAME' is not running."
  fi
  if command -v termux-wake-unlock >/dev/null 2>&1; then
    termux-wake-unlock >/dev/null 2>&1 || true
  fi
}

cmd_status() {
  if command -v tmux >/dev/null 2>&1 && tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Status: RUNNING (tmux session '$SESSION_NAME')"
    if [[ -f "$LOG_FILE" ]]; then
      echo "--- Recent log ($LOG_FILE) ---"
      tail -n 12 "$LOG_FILE"
    fi
  else
    echo "Status: STOPPED (no tmux session '$SESSION_NAME')"
  fi
}

cmd_open() {
  local port="1234"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --port) port="$2"; shift 2 ;;
      *) echo "Error: unknown option for open: $1" >&2; exit 2 ;;
    esac
  done
  validate_port "$port"
  local url="http://127.0.0.1:$port"
  if command -v termux-open-url >/dev/null 2>&1; then
    termux-open-url "$url"
    echo "Opened $url"
  else
    echo "Open in browser: $url"
  fi
}

cmd_new_notebook() {
  if [[ $# -lt 1 ]]; then
    echo "Error: new-notebook requires <path>" >&2
    exit 2
  fi
  local out_path="$1"
  shift
  local title="Research Notebook"
  local template="blank"

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --title) title="$2"; shift 2 ;;
      --template) template="$2"; shift 2 ;;
      *) echo "Error: unknown option for new-notebook: $1" >&2; exit 2 ;;
    esac
  done

  python3 - "$out_path" "$title" "$template" <<'PY'
import pathlib, sys, uuid

out_path = pathlib.Path(sys.argv[1]).expanduser()
title = sys.argv[2]
template = sys.argv[3]

if template not in {"blank", "sciml", "quant"}:
    raise SystemExit(f"Unsupported template '{template}'. Choose sciml, quant, or blank.")

out_path.parent.mkdir(parents=True, exist_ok=True)

cells = []
def add_cell(code, hidden=False):
    cells.append((str(uuid.uuid4()), code.rstrip(), hidden))

add_cell(f'md"""\n# {title}\n\nCreated for Termux Pluto Mobile Lab (`{template}` template).\n"""', hidden=True)

if template == "sciml":
    add_cell('using Pkg\n# Activate a lightweight local project to keep mobile RAM low:\n# Pkg.activate(joinpath(@__DIR__))')
    add_cell('begin\n\t# Modular SciML imports (avoid full DifferentialEquations.jl on mobile)\n\tusing OrdinaryDiffEqTsit5\n\tusing Statistics\nend')
    add_cell('function oscillator!(du, u, p, t)\n\tk, c = p\n\tdu[1] = u[2]\n\tdu[2] = -k * u[1] - c * u[2]\nend')
    add_cell('begin\n\tu0 = [1.0, 0.0]\n\tp = (2.0, 0.15)\n\tprob = ODEProblem(oscillator!, u0, (0.0, 20.0), p)\n\tsol = solve(prob, Tsit5(); reltol=1e-6, abstol=1e-8)\n\t(t_end = sol.t[end], x_end = sol.u[end][1])\nend')
elif template == "quant":
    add_cell('using Statistics, Random')
    add_cell('function simulate_gbm(; s0=100.0, mu=0.08, sigma=0.20, T=1.0, steps=252, paths=200, seed=42)\n\trng = MersenneTwister(seed)\n\tdt = T / steps\n\tdrift = (mu - 0.5 * sigma^2) * dt\n\tvol = sigma * sqrt(dt)\n\tterminal = Vector{Float64}(undef, paths)\n\tfor i in 1:paths\n\t\ts = s0\n\t\tfor _ in 1:steps\n\t\t\ts *= exp(drift + vol * randn(rng))\n\t\tend\n\t\tterminal[i] = s\n\tend\n\treturn terminal\nend')
    add_cell('begin\n\tsamples = simulate_gbm()\n\t(\n\t\tmean_terminal = round(mean(samples); digits=2),\n\t\tmedian_terminal = round(median(samples); digits=2),\n\t\tp05 = round(quantile(samples, 0.05); digits=2),\n\t\tp95 = round(quantile(samples, 0.95); digits=2),\n\t)\nend')
else:
    add_cell('md"Write your reactive Julia expressions below."', hidden=True)
    add_cell('x = 1 + 1')

lines = [
    "### A Pluto.jl notebook ###",
    "# v0.20.0",
    "",
    "using Markdown",
    "using InteractiveUtils",
    "",
]
for cid, code, _ in cells:
    lines.append(f"# ╔═╡ {cid}")
    lines.append(code)
    lines.append("")

lines.append("# ╔═╡ Cell order:")
for cid, _, hidden in cells:
    prefix = "# ╟─" if hidden else "# ╠═"
    lines.append(f"{prefix}{cid}")
lines.append("")

out_path.write_text("\n".join(lines), encoding="utf-8")
print(f"Created Pluto notebook: {out_path} ({len(cells)} cells)")
PY
}

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

SUBCMD="$1"
shift
case "$SUBCMD" in
  start) cmd_start "$@" ;;
  stop) cmd_stop "$@" ;;
  status) cmd_status "$@" ;;
  open) cmd_open "$@" ;;
  new-notebook) cmd_new_notebook "$@" ;;
  -h|--help) usage ;;
  *) echo "Error: unknown command '$SUBCMD'" >&2; usage >&2; exit 2 ;;
esac
