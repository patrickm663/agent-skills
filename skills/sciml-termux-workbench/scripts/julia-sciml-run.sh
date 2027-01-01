#!/data/data/com.termux/files/usr/bin/env bash
# Wrapper to run Julia SciML workloads safely within Termux mobile RAM/CPU budgets.

set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

PROJECT=""
THREADS="${JULIA_NUM_THREADS:-2}"
THREADS_SET=0
PRECOMPILE_TASKS="${JULIA_NUM_PRECOMPILE_TASKS:-1}"
OPENBLAS_THREADS="${OPENBLAS_NUM_THREADS:-1}"
IMAGE_THREADS="${JULIA_IMAGE_THREADS:-2}"
ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
HEAP_HINT="1500M"
BIG_CORES=0
CPU_MASK=""
COMPILE_MIN=0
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
  --big-cores              Pin to highest-frequency CPUs on heterogeneous SoCs
  --cpus <mask>            Pin via taskset -c <mask> (e.g. 6-7 or 0-7)
  --compile-min            Pass --compile=min for one-shot Pkg/orchestration scripts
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
      THREADS_SET=1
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
    --big-cores)
      BIG_CORES=1
      shift
      ;;
    --cpus)
      [[ $# -ge 2 ]] || { echo "Error: --cpus requires a cpulist mask" >&2; exit 2; }
      CPU_MASK="$2"
      shift 2
      ;;
    --compile-min)
      COMPILE_MIN=1
      shift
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

if [[ "$BIG_CORES" -eq 1 && -z "$CPU_MASK" ]]; then
  DETECTED_BIG="$(python3 -B -c '
import re
from pathlib import Path

def parse(spec):
    out = set()
    for part in spec.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = map(int, part.split("-", 1))
            out.update(range(a, b + 1))
        else:
            out.add(int(part))
    return out

freqs = {}
root = Path("/sys/devices/system/cpu")
if root.is_dir():
    for entry in root.iterdir():
        m = re.fullmatch(r"cpu(\d+)", entry.name)
        if not m:
            continue
        f = entry / "cpufreq" / "cpuinfo_max_freq"
        try:
            freqs[int(m.group(1))] = int(f.read_text().strip())
        except Exception:
            pass
if len(freqs) >= 2 and len(set(freqs.values())) > 1:
    peak = max(freqs.values())
    big = {c for c, v in freqs.items() if v == peak}
    try:
        st = Path("/proc/self/status").read_text()
        m = re.search(r"^Cpus_allowed_list:\s*(\S+)", st, re.M)
        if m:
            big &= parse(m.group(1))
    except Exception:
        pass
    if big:
        print(",".join(map(str, sorted(big))))
' 2>/dev/null || true)"
  if [[ -n "$DETECTED_BIG" ]]; then
    CPU_MASK="$DETECTED_BIG"
    if [[ "$THREADS_SET" -eq 0 ]]; then
      THREADS="$(printf '%s' "$CPU_MASK" | tr ',' '\n' | wc -l | tr -d ' ')"
    fi
  fi
fi

export JULIA_NUM_THREADS="$THREADS"
export JULIA_NUM_PRECOMPILE_TASKS="$PRECOMPILE_TASKS"
export OPENBLAS_NUM_THREADS="$OPENBLAS_THREADS"
export JULIA_IMAGE_THREADS="$IMAGE_THREADS"
export MALLOC_ARENA_MAX="$ARENA_MAX"
export GKSwstype="${GKSwstype:-100}"

CMD=("$JULIA_BIN" "--heap-size-hint=$HEAP_HINT")
if [[ "$COMPILE_MIN" -eq 1 ]]; then
  CMD+=("--compile=min")
fi
if [[ -n "$PROJECT" ]]; then
  CMD+=("--project=$PROJECT")
fi
if [[ -n "$CPU_MASK" ]] && command -v taskset >/dev/null 2>&1; then
  CMD=("taskset" "-c" "$CPU_MASK" "${CMD[@]}")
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

CPU_SUMMARY=""
if [[ -n "$CPU_MASK" ]]; then
  CPU_SUMMARY=" cpus=$CPU_MASK"
fi
echo "[julia-sciml-run] exit=$STATUS elapsed=$ELAPSED threads=$THREADS precompile_tasks=$PRECOMPILE_TASKS blas_threads=$OPENBLAS_THREADS image_threads=$IMAGE_THREADS malloc_arena=$ARENA_MAX heap=$HEAP_HINT$CPU_SUMMARY" >&2
exit "$STATUS"
