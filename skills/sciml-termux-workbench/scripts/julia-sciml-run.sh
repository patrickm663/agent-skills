#!/data/data/com.termux/files/usr/bin/env bash
# Wrapper to run Julia SciML workloads safely within Termux mobile RAM/CPU budgets.

set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

PROJECT=""
THREADS="${JULIA_NUM_THREADS:-2}"
PRECOMPILE_TASKS="${JULIA_NUM_PRECOMPILE_TASKS:-1}"
OPENBLAS_THREADS="${OPENBLAS_NUM_THREADS:-1}"
IMAGE_THREADS="${JULIA_IMAGE_THREADS:-1}"
ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
HEAP_HINT="1500M"
WAKE_LOCK=0
EVAL_EXPR=""

usage() {
  cat <<'EOF'
Usage: julia-sciml-run.sh [options] (<script.jl> [args...] | --eval <expr>)

Options:
  --project <dir>          Pass --project=<dir> to Julia
  --threads <N>            Set JULIA_NUM_THREADS (default: 2)
  --precompile-tasks <N>   Set JULIA_NUM_PRECOMPILE_TASKS (default: 1)
  --heap <size>            Set --heap-size-hint (default: 1500M)
  --wake-lock              Acquire termux-wake-lock for the duration of the run
  --eval <expr>            Evaluate an inline Julia expression instead of a file
  -h, --help               Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      [[ $# -ge 2 ]] || { echo "Error: --project requires a path" >&2; exit 2; }
      PROJECT="$2"
      shift 2
      ;;
    --threads)
      [[ $# -ge 2 ]] || { echo "Error: --threads requires a number" >&2; exit 2; }
      THREADS="$2"
      shift 2
      ;;
    --precompile-tasks)
      [[ $# -ge 2 ]] || { echo "Error: --precompile-tasks requires a number" >&2; exit 2; }
      PRECOMPILE_TASKS="$2"
      shift 2
      ;;
    --heap)
      [[ $# -ge 2 ]] || { echo "Error: --heap requires a size (e.g. 1500M)" >&2; exit 2; }
      HEAP_HINT="$2"
      shift 2
      ;;
    --wake-lock)
      WAKE_LOCK=1
      shift
      ;;
    --eval)
      [[ $# -ge 2 ]] || { echo "Error: --eval requires an expression" >&2; exit 2; }
      EVAL_EXPR="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      break
      ;;
  esac
done

JULIA_BIN="$(command -v julia || true)"
if [[ -z "$JULIA_BIN" ]]; then
  echo "Error: julia wrapper not found in PATH ($HOME/.local/bin)" >&2
  exit 127
fi

if [[ -z "$EVAL_EXPR" && $# -lt 1 ]]; then
  echo "Error: provide <script.jl> or --eval <expr>" >&2
  usage >&2
  exit 2
fi

WAKE_LOCK_DIR="${TMPDIR:-/data/data/com.termux/files/usr/tmp}/termux-wake-lock.pids"

cleanup() {
  if [[ "$WAKE_LOCK" -eq 1 ]] && command -v termux-wake-unlock >/dev/null 2>&1; then
    rm -f "$WAKE_LOCK_DIR/$$" 2>/dev/null || true
    local live=0 f pid
    if [[ -d "$WAKE_LOCK_DIR" ]]; then
      for f in "$WAKE_LOCK_DIR"/*; do
        [[ -e "$f" ]] || continue
        pid="${f##*/}"
        if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
          live=$((live + 1))
        else
          rm -f "$f" 2>/dev/null || true
        fi
      done
    fi
    if [[ "$live" -eq 0 ]]; then
      termux-wake-unlock >/dev/null 2>&1 || true
    fi
  fi
}
trap cleanup EXIT

if [[ "$WAKE_LOCK" -eq 1 ]] && command -v termux-wake-lock >/dev/null 2>&1; then
  mkdir -p "$WAKE_LOCK_DIR" 2>/dev/null || true
  : > "$WAKE_LOCK_DIR/$$" 2>/dev/null || true
  termux-wake-lock >/dev/null 2>&1 || true
fi

export JULIA_NUM_THREADS="$THREADS"
export JULIA_NUM_PRECOMPILE_TASKS="$PRECOMPILE_TASKS"
export OPENBLAS_NUM_THREADS="$OPENBLAS_THREADS"
export JULIA_IMAGE_THREADS="$IMAGE_THREADS"
export MALLOC_ARENA_MAX="$ARENA_MAX"
export GKSwstype="${GKSwstype:-100}"

CMD=("$JULIA_BIN" "--heap-size-hint=$HEAP_HINT")
if [[ -n "$PROJECT" ]]; then
  CMD+=("--project=$PROJECT")
fi

if [[ -n "$EVAL_EXPR" ]]; then
  CMD+=("-e" "$EVAL_EXPR")
else
  SCRIPT="$1"
  shift
  if [[ ! -f "$SCRIPT" ]]; then
    echo "Error: script not found: $SCRIPT" >&2
    exit 1
  fi
  CMD+=("$SCRIPT" "$@")
fi

START_NS="$(python3 -c 'import time; print(time.monotonic_ns())')"
set +e
"${CMD[@]}"
STATUS=$?
set -e
ELAPSED="$(python3 -c "import time; print(f'{(time.monotonic_ns() - $START_NS) / 1e9:.2f}s')")"

echo "[julia-sciml-run] exit=$STATUS elapsed=$ELAPSED threads=$THREADS precompile_tasks=$PRECOMPILE_TASKS blas_threads=$OPENBLAS_THREADS image_threads=$IMAGE_THREADS malloc_arena=$ARENA_MAX heap=$HEAP_HINT" >&2
exit "$STATUS"
