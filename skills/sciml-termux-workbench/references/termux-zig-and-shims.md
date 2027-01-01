# Termux Zig, glibc Shims, and Julia 1.13 Notes

## Why `LD_PRELOAD` of `uv_cpu_info` fails on Julia 1.13

- Julia's `sys.so` binds `uv_cpu_info` directly via `libjulia-internal.so`, bypassing `RTLD_DEFAULT`.
- Inside `libjulia-internal.so`, `uv_cpu_info` opens `/proc/stat` through `open@plt` -> `fdopen@plt`.
- `~/research/JuliaTermux/shim/uv_cpu_info.zig` (opt-in via `JULIA_TERMUX_CPUINFO_SHIM=1`, 5.6 KiB `-O ReleaseSmall -fstrip`) intercepts only `EACCES` on read-only opens of `/proc/stat` and returns a `pipe2` fd with zero-counter `cpu`/`cpu0..cpuN-1` lines. `libuv` then executes its own native `/proc/cpuinfo` and `cpufreq` parsing with zero struct-ABI coupling (`cpu_times` remain honestly zero).

## `zig cc` as the Termux `aarch64-linux-gnu` toolchain

- Termux `clang` targets Android bionic (`aarch64-linux-android`), which clashes with glibc Julia.
- Use `zig cc -target aarch64-linux-gnu.2.28 -mcpu=cortex_a76` (`~/research/JuliaTermux/zig/zig-glibc-cc` and `zig-glibc-c++`) to compile C/C++ `.so` libraries for `ccall` or link against `libjulia.so.1.13`.
- Pass `-Wno-nullability-completeness` when compiling against `julia.h` to suppress >1,000 clang nullability warnings.
- For zero-TTFX numeric CSV loading and writing without `CSV.jl`/`DataFrames.jl`, use standalone [`FastCSV.jl`](https://github.com/patrickm663/FastCSV.jl) (v0.2: `deps/usr/lib/libfast_csv.so`, 82 KiB; `@Vector(16, u8)` SIMD + POSIX `mmap` + multithreading + `Float32`/`Int64` + `cols` + `write_matrix`; on 100k×8 CSV: `74.9 ms / 6.1 MiB` read with `threads=2` and `115.5 ms / 3 KiB` write vs `365.8 ms / 110.2 MiB` and `483.5 ms / 329.6 MiB` pure Julia).
- For ultra-fast standalone Termux CLI helpers (status probes, socket clients, hooks), compile statically with `zig build-exe -O ReleaseSmall -fstrip -target aarch64-linux-musl -lc`: no `patchelf` is needed and cold start is ~3.5 ms (e.g. `~/research/JuliaTermux/zig/daemon_probe.zig` → `~/.local/bin/julia-daemon-probe`, 107 KiB, **168.8× faster** than `python3 -B julia_mcp_server.py --daemon-status` at 599.8 ms).

## Zig 0.17 pitfalls

- Array repeat `**` was removed; use `@splat(0)`.
- `std.fmt.bufPrintZ` was removed; use `std.fmt.bufPrint(buf[0 .. buf.len - 1], ...)` and append `buf[out.len] = 0`.
- `std.os.argv` was removed; use `pub fn main(init: std.process.Init.Minimal) u8` and read `init.args.vector`.
- For portable POSIX `mmap` without fragile `struct stat` ABI bindings, use `open(path, 0)` + `lseek(fd, 0, 2)` (`SEEK_END == 2`) + `mmap(null, len, 1, 2, fd, 0)`, falling back to ISO C89 `fopen`/`fread`/`ferror`/`fclose` when `lseek`/`mmap` fail or on Windows.
- Prefer `extern "c"` POSIX calls (`open`/`read`/`close`/`dlsym`/`pipe2`) for small glibc shims to stay resilient across Zig minor versions.

## Julia 1.13 pitfalls

- `Base.Sys.CPUinfo` has flattened field names (`Symbol("cpu_times!user")`, `Symbol("cpu_times!idle")`), not a nested `cpu_times` struct. Use `getfield(c, Symbol("cpu_times!user"))`.
- Inside `open(...) do io ... end`, `return` exits the anonymous closure rather than the enclosing function; assign the result (`val = open(...) do io ... end; return val`).
- `--output-o --trim=...` requires `--sysimage="$JULIA_ROOT/lib/julia/sys.so" --output-incremental=no` (otherwise Julia fails with `ERROR: File "boot.jl" not found`).
- For standalone `--trim=safe` executables without `JuliaC.jl`, pass Julia's bundled `"$JULIA_ROOT/share/julia/test/trimming/juliac-buildscript.jl" "$PWD/app.jl" --output-exe true` with `--strip-ir --strip-metadata --experimental --trim=safe` (absolute script path, because `juliac-buildscript.jl` resolves relative paths against its own directory). Link the resulting `!<arch>` archive via `zig-glibc-cc` with `-Wl,--whole-archive app-o.a -Wl,--no-whole-archive -Wl,--export-dynamic` and `-ljulia -ljulia-internal -lm -ldl -lpthread`, then run `patchelf --set-interpreter "$PREFIX/glibc/lib/ld-linux-aarch64.so.1"`. Without `-Wl,--whole-archive` the linker drops the archive; without `-Wl,--export-dynamic` Julia fails with `Image file failed consistency check`.
- Use `~/research/JuliaTermux/zig/juliac-termux` (`--exe` / `--lib`, `--trim safe|unsafe|no`) to wrap the `juliac-buildscript.jl` + `zig-glibc-cc` pipeline. Never `dlopen`/call a `--trim=safe --output-lib` `.so` from *inside* a running Julia process (two Julia runtime images collide on `jl_autoinit_and_adopt_thread` → `SIGABRT`) or bionic Termux `python3`; test and consume `--lib` outputs from a standalone glibc C/Zig host compiled via `zig-glibc-cc` + `patchelf`.
