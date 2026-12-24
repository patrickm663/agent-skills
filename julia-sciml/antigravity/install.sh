#!/data/data/com.termux/files/usr/bin/env bash
set -euo pipefail

# Portable installer for the julia-sciml Antigravity plugin (Arch Linux & Android Termux)
# Usage:
#   ./install.sh                      # Check deps, chmod scripts, validate & install plugin
#   ./install.sh --install-julia-dev  # Also quietly install global Julia dev toolchain
#   ./install.sh --dry-run            # Validate & print actions without installing

PLUGIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${AGY_LOG_DIR:-${TMPDIR:-/tmp}/agy-logs}"
COLD_GATE="${PLUGIN_DIR}/skills/julia-cold-gate/scripts/cold_gate.jl"
INSTALL_JULIA_DEV=0
DRY_RUN=0

for arg in "$@"; do
  case "$arg" in
    --install-julia-dev) INSTALL_JULIA_DEV=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help)
      sed -n '4,8p' "$0" | sed 's/^# //'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

detect_env() {
  if [[ -n "${TERMUX_VERSION:-}" ]] || [[ "${PREFIX:-}" == *"com.termux"* ]]; then
    echo "termux"
  elif [[ -f /etc/arch-release ]] || command -v pacman >/dev/null 2>&1; then
    echo "arch"
  else
    echo "linux"
  fi
}

ENV_KIND="$(detect_env)"
echo "[julia-sciml] Environment: ${ENV_KIND} | Log dir: ${LOG_DIR}"
mkdir -p "${LOG_DIR}"

# 1. Ensure executable permissions and Termux shebangs
chmod +x "${PLUGIN_DIR}"/scripts/*.py "${PLUGIN_DIR}"/install.sh "${COLD_GATE}"
if [[ "${ENV_KIND}" == "termux" ]] && command -v termux-fix-shebang >/dev/null 2>&1; then
  termux-fix-shebang "${PLUGIN_DIR}"/scripts/*.py "${PLUGIN_DIR}"/install.sh "${COLD_GATE}" 2>/dev/null || true
fi

# 2. Check prerequisites (never auto-sudo)
missing=()
command -v python3 >/dev/null 2>&1 || missing+=("python3")

if (( ${#missing[@]} > 0 )); then
  echo "[julia-sciml] Missing required tools: ${missing[*]}"
  case "${ENV_KIND}" in
    arch)   echo "  Install on Arch:   sudo pacman -S --needed python" ;;
    termux) echo "  Install on Termux: pkg install -y python" ;;
    *)      echo "  Install python3." ;;
  esac
fi

if ! command -v julia >/dev/null 2>&1; then
  echo "[julia-sciml] Note: 'julia' not found on non-interactive PATH."
  echo "  Expose julia on PATH (or set its full path in mcp_config.json) before starting agy."
elif (( INSTALL_JULIA_DEV == 1 )); then
  echo "[julia-sciml] Installing global Julia dev tools quietly -> ${LOG_DIR}/global-dev.log"
  if (( DRY_RUN == 0 )); then
    JULIA_PRECOMPILE_ENV=()
    if [[ "${ENV_KIND}" == "termux" ]]; then
      JULIA_PRECOMPILE_ENV=("JULIA_NUM_PRECOMPILE_TASKS=1")
    fi
    env "${JULIA_PRECOMPILE_ENV[@]}" CI=true NO_COLOR=1 julia --startup-file=no -e '
      using Pkg
      log = joinpath(get(ENV, "AGY_LOG_DIR", joinpath(get(ENV, "TMPDIR", "/tmp"), "agy-logs")), "global-dev.log")
      mkpath(dirname(log))
      pkgs = ["Revise", "TestEnv", "ReTestItems", "JET", "Aqua", "Chairmarks", "DifferentiationInterface", "FiniteDifferences"]
      try
        open(log, "w") do io
          redirect_stdio(stdout=io, stderr=io) do
            Pkg.add(pkgs; io=io)
          end
        end
        println("OK: global Julia dev toolchain installed (log: ", log, ")")
      catch err
        lines = isfile(log) ? readlines(log) : String[]
        tail = join(lines[max(1, end - 14):end], "\n")
        println(stderr, "ERR: global dev install failed: ", sprint(showerror, err))
        println(stderr, "--- log tail (", log, ") ---\n", tail)
        exit(1)
      end
    '
  fi
fi

# 3. Validate & install into Antigravity CLI (agy)
if command -v agy >/dev/null 2>&1; then
  echo "[julia-sciml] Running strict validation..."
  agy plugin validate --strict "${PLUGIN_DIR}"
  if (( DRY_RUN == 0 )); then
    echo "[julia-sciml] Installing plugin..."
    agy plugin install "${PLUGIN_DIR}"
  else
    echo "[julia-sciml] Dry run: skipped 'agy plugin install ${PLUGIN_DIR}'"
  fi
else
  echo "[julia-sciml] 'agy' not found on PATH. Once installed, run:"
  echo "  agy plugin validate --strict \"${PLUGIN_DIR}\""
  echo "  agy plugin install \"${PLUGIN_DIR}\""
fi

# 4. Termux & global hook hints
if [[ "${ENV_KIND}" == "termux" ]]; then
  echo "[julia-sciml] Termux tip: mcp_config.json uses --threads=2 and JULIA_NUM_PRECOMPILE_TASKS=1 to stay within mobile RAM/thermals."
fi

GLOBAL_HOOKS="${HOME:+${HOME}/.gemini/config/hooks.json}"
if [[ -n "${GLOBAL_HOOKS}" && -f "${GLOBAL_HOOKS}" ]] && grep -q "PostToolUse" "${GLOBAL_HOOKS}" 2>/dev/null; then
  echo "[julia-sciml] Heads-up: global PostToolUse hook detected in ${GLOBAL_HOOKS}."
  echo "  Ensure it skips outputs tagged with '[full trace:' or 'COLD_GATE [' (or excludes mcp_julia-sciml_julia_.*)."
fi

echo "[julia-sciml] Done."
