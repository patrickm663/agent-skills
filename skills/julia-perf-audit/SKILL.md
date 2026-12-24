---
name: julia-perf-audit
description: Audit Julia performance, allocations, type stability and dynamic dispatch. Use for hot functions, compiler diagnostics, unexpectedly slow Julia code or a suspected Julia performance regression.
---

# Julia performance audit

Resolve [scripts/audit.jl](scripts/audit.jl) beside this skill and use the target package's Julia project. Prefer a warm Julia session through `julia_eval` when available, setting `env_path` to the absolute project root. Otherwise run a driver with `julia --startup-file=no --project=/path/to/project driver.jl` and warm the target call in the same process. If Julia is unavailable, provide a runnable audit script and identify the measurements that still need execution.

Load the target package and include the helper once per Julia session. Supply concrete, representative inputs. Use repeatable inputs or reset state between runs for a mutating or stochastic kernel.

```julia
include("/absolute/path/to/audit.jl");
JuliaPerfAudit.audit_call(my_kernel, (x_sample, p_sample); target_modules=(MyPkg,))
JuliaPerfAudit.audit_package(MyPkg)
```

Choose the call audit for a specific signature and the package audit for package-wide JET diagnostics. The call audit reports bytes allocated after warmup, up to five JET findings and timing if Chairmarks is available. Set `benchmark=false` for calls with side effects or when only allocations and inference matter. Full JET output spills to `$JULIA_SCIML_LOG_DIR`; open it only when a finding needs deeper call-site context. Report missing optional tools and use `@code_warntype` for targeted inference checks when JET is unavailable. Follow a diagnostic to its source before suggesting a function barrier, a concrete field or element type, a fix for a captured binding, or preallocation compatible with the project's AD backend.
