module JuliaPerfAudit

using Dates

function _log_dir()::String
    override = get(ENV, "AGY_LOG_DIR", "")
    !isempty(override) && return override
    return joinpath(get(ENV, "TMPDIR", "/tmp"), "agy-logs")
end

function _spill(prefix::String, content::String)::String
    dir = _log_dir()
    mkpath(dir)
    ts = Dates.format(now(), "yyyymmdd-HHMMSS")
    path = joinpath(dir, "$(prefix)-$(ts)-$(getpid()).log")
    write(path, content)
    return path
end

function _load_optional(pkg::Symbol)
    try
        @eval Main using $pkg
        return getfield(Main, pkg)
    catch
        return nothing
    end
end

"""
    audit_call(f, args::Tuple; target_modules=nothing, max_reports::Int=5, benchmark::Bool=true)

Compact audit of `f(args...)`: JET.@report_opt + warmup-excluded @allocated + optional Chairmarks timing.
"""
function audit_call(f, args::Tuple; target_modules=nothing, max_reports::Int=5, benchmark::Bool=true)
    f(args...)
    alloc_bytes = @allocated f(args...)

    jet_summary = "JET not installed in active/global env"
    log_path = ""
    JET = _load_optional(:JET)
    if JET !== nothing
        argtypes = Tuple{map(typeof, args)...}
        rep = target_modules === nothing ?
            JET.report_opt(f, argtypes) :
            JET.report_opt(f, argtypes; target_modules=target_modules)
        reports = JET.get_reports(rep)
        n = length(reports)
        if n == 0
            jet_summary = "JET opt: 0 issues"
        else
            full_txt = sprint(show, MIME("text/plain"), rep)
            log_path = _spill("jet-opt", full_txt)
            lines = String[]
            for r in reports[1:min(n, max_reports)]
                push!(lines, "  - " * first(split(sprint(show, r), "\n")))
            end
            jet_summary = "JET opt: $(n) issue(s) (showing top $(min(n, max_reports))):\n" * join(lines, "\n")
        end
    end

    bench_summary = ""
    if benchmark
        Chairmarks = _load_optional(:Chairmarks)
        if Chairmarks !== nothing
            b = Chairmarks.benchmark(() -> f(args...); seconds=0.5)
            s = minimum(b)
            bench_summary = " | min_time=$(round(s.time * 1e6; digits=2))us, allocs=$(s.allocs), bytes=$(s.bytes)"
        end
    end

    println("PERF [$(nameof(f))]: allocated=$(alloc_bytes)B$(bench_summary)")
    println(jet_summary)
    !isempty(log_path) && println("Full JET log: $(log_path)")
    return (; alloc_bytes, log_path)
end

"""
    audit_package(mod::Module; max_reports::Int=5)

Run `JET.report_package(mod)` with compact top-N summary and full spill log.
"""
function audit_package(mod::Module; max_reports::Int=5)
    JET = _load_optional(:JET)
    JET === nothing && error("Install JET in your global Julia env: julia -e 'using Pkg; Pkg.add(\"JET\")'")
    rep = JET.report_package(mod)
    reports = JET.get_reports(rep)
    n = length(reports)
    if n == 0
        println("JET package [$(nameof(mod))]: 0 issues")
        return (; count=0, log_path="")
    end
    full_txt = sprint(show, MIME("text/plain"), rep)
    log_path = _spill("jet-pkg", full_txt)
    println("JET package [$(nameof(mod))]: $(n) issue(s) (top $(min(n, max_reports))):")
    for r in reports[1:min(n, max_reports)]
        println("  - ", first(split(sprint(show, r), "\n")))
    end
    println("Full JET log: $(log_path)")
    return (; count=n, log_path)
end

end # module
