---
name: julia-perf-audit
description: Run compact type-stability, dynamic-dispatch, allocation, and microbenchmark audits on Julia functions or packages using JET, Chairmarks, and @allocated.
---

# Julia Performance & Type-Stability Audit

Use this skill when auditing hot loops, checking for runtime dispatch or hidden allocations, or investigating Julia performance regressions.

## Workflow
1. Run inside the warm `julia_eval` MCP session (never cold bash unless explicitly verifying precompilation).
2. Include the compact helper script from this skill directory:
   ```julia
   include("<skill_dir>/scripts/audit.jl");
   ```
3. Audit a specific call signature with realistic, concrete input values:
   ```julia
   JuliaPerfAudit.audit_call(my_kernel, (x_sample, p_sample); target_modules=(MyPkg,))
   ```
4. For package-wide static checks, run:
   ```julia
   JuliaPerfAudit.audit_package(MyPkg)
   ```
5. Interpret the fixed-budget output (top 5 unique `JET` reports, warmup-excluded `@allocated` bytes, `Chairmarks.@be` min time & allocs). Only open the spill log in `${AGY_LOG_DIR:-${TMPDIR:-/tmp}}/agy-logs/` if an issue needs deeper call-site context.

## Fix Priority Order
1. Eliminate `Core.Box` captured variables (`let` blocks or explicit structs).
2. Concretize struct fields and container element types (`Vector{Float64}`, not `Vector{Real}`).
3. Replace dynamic dispatch on abstract types with function barriers.
4. Preallocate scratch buffers outside inner loops (except on reverse-mode AD paths that forbid mutation).
