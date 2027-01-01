# Termux Zig, glibc Shims, and Julia 1.13 Notes

## Why `LD_PRELOAD` of `uv_cpu_info` fails on Julia 1.13

- Julia's `sys.so` binds `uv_cpu_info` directly via `libjulia-internal.so`, bypassing `RTLD_DEFAULT`.
- Inside `libjulia-internal.so`, `uv_cpu_info` opens `/proc/stat` through `open@plt` -> `fdopen@plt`.
- `~/research/JuliaTermux/shim/uv_cpu_info.zig` (opt-in via `JULIA_TERMUX_CPUINFO_SHIM=1`, 5.6 KiB `-O ReleaseSmall -fstrip`) intercepts only `EACCES` on read-only opens of `/proc/stat` and returns a `pipe2` fd with zero-counter `cpu`/`cpu0..cpuN-1` lines. `libuv` then executes its own native `/proc/cpuinfo` and `cpufreq` parsing with zero struct-ABI coupling (`cpu_times` remain honestly zero).

## `zig cc` as the Termux `aarch64-linux-gnu` toolchain

- Termux `clang` targets Android bionic (`aarch64-linux-android`), which clashes with glibc Julia.
- Use `zig cc -target aarch64-linux-gnu.2.28 -mcpu=cortex_a76` (`~/research/JuliaTermux/zig/zig-glibc-cc` and `zig-glibc-c++`) to compile C/C++ `.so` libraries for `ccall` or link against `libjulia.so.1.13`.
- Pass `-Wno-nullability-completeness` when compiling against `julia.h` to suppress >1,000 clang nullability warnings.
- For zero-TTFX CSV loading and writing without `CSV.jl`/`DataFrames.jl`, use standalone [`FastCSV.jl`](https://github.com/patrickm663/FastCSV.jl) (v0.4.0: `deps/usr/lib/libfast_csv.so`, 106 KiB; `@Vector(16, u8)` SIMD + POSIX `mmap` + multithreading + `Float32`/`Int64`/`String` + `cols` + 32-row tiling + out-of-core `eachchunk` + single-line RFC 4180 `read_table`/`write_table`; on 100k×8 numeric CSV: cold TTFR `1.53 s` vs `3.49 s` for `CSV.jl 1.3.0`, 2-thread read `69.1 ms / 6.1 MiB` vs `59.1 ms / 17.4 MiB`, write `122.5 ms / 3 KiB` vs `105.0 ms / 64.7 MiB`; on 100k×4 mixed table: `write_table` `34.8 ms / 2.9 MiB` vs `CSV.write` `39.7 ms / 4.6 MiB`).
- For zero-TTFX binary array interop with Python/NumPy without `PyCall`/`NPZ`, use standalone [`FastNPY.jl`](https://github.com/patrickm663/FastNPY.jl) (v0.1.0: `deps/usr/lib/libfast_npy.so`, 23 KiB, 0.5 s precompile; `.npy` v1/v2/v3 + uncompressed `.npz` ZIP `STORE` with CRC-32 across `Float64`/`Float32`/`Int64`/`Int32`/`UInt8`/`Bool` 0D–8D and `:F`/`:C` order; on 100k×8 `Float64`: `5.1 ms` / ~1.17 GiB/s read vs `6.2 ms` for `numpy.load`).
- For glibc 2.33+ symbols such as `mallinfo2()` (absent in `gnu.2.28`), target `-target aarch64-linux-gnu.2.33` (e.g. `~/research/JuliaTermux/zig/mem_probe.zig` → `~/.local/lib/libtermux_mem.so`, 4.0 KiB, 80-byte 10×`usize` layout with `arena=0, uordblks=56, fordblks=64, keepcost=72`, used by `julia_mcp_server.py` with `JULIA_MCP_TRIM_FRAG_MIB=64.0` on Termux / `0.0` on Arch for arena-only `malloc_trim(0)` without forcing `GC.gc(true)`).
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

## Zig-backed Julia package publishing & CI

- **Keep runtime `[deps]` stdlib-only** (`Libdl`, plus lazy `Downloads` and `SHA` for `Pkg.build` / `download_prebuilt!`). Load `Downloads`/`SHA` lazily via `Base.require(Base.PkgId(UUID(...), ...))` + `Base.invokelatest` so normal `using` stays fast, and pass `stale_deps=(ignore=[:Downloads, :SHA],)` to `Aqua.test_all`.
- **Julia 1.10 `SHA` stdlib compat:** `SHA` is `v0.7.0` on Julia 1.10 and `v1.0.0` on Julia 1.11+. Always declare `SHA = "0.7, 1"` in `[compat]` (writing `SHA = "1"` breaks Julia 1.10 `julia-buildpkg`).
- **Single-job 5-target release binaries:** Cross-compile pure-Zig C-ABI shared libraries for `aarch64-linux-gnu.2.28`, `x86_64-linux-gnu.2.28`, `aarch64-macos`, `x86_64-macos`, and `x86_64-windows-gnu` in one Ubuntu release workflow job, and publish `SHA256SUMS` alongside the binaries.
- **GitHub Actions `macos-latest` arm64 runner timeouts:** `macos-latest` runners frequently suffer capacity cancellations; keep Ubuntu required (`1.10` + `1`) and run a single `macos-latest` (`1`) job with `continue-on-error: true`.
