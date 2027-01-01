module QuietPkg

using Dates
using Pkg

function _log_dir()::String
    for key in ("JULIA_SCIML_LOG_DIR", "AGY_LOG_DIR")
        override = get(ENV, key, "")
        !isempty(override) && return override
    end
    return joinpath(tempdir(), "julia-sciml-logs")
end

function _direct_deps()::Dict{String,Union{VersionNumber,Nothing}}
    out = Dict{String,Union{VersionNumber,Nothing}}()
    for (_, dep) in Pkg.dependencies()
        dep.is_direct_dep && (out[dep.name] = dep.version)
    end
    return out
end

function _format_delta(before::Dict, after::Dict)::String
    added = String[]
    removed = String[]
    changed = String[]

    for (k, v) in sort!(collect(after); by=first)
        if !haskey(before, k)
            push!(added, "+$(k)@$(something(v, "dev"))")
        elseif before[k] != v
            push!(changed, "~$(k):$(something(before[k], "dev"))->$(something(v, "dev"))")
        end
    end
    for k in sort!(collect(keys(before)))
        haskey(after, k) || push!(removed, "-$(k)")
    end

    parts = vcat(added, changed, removed)
    return isempty(parts) ? "no direct-dep changes" : join(parts, ", ")
end

function _tail_file(path::String, n::Int=15)::String
    isfile(path) || return ""
    lines = readlines(path)
    return join(lines[max(1, end - n + 1):end], "\n")
end

"""
    run_pkg(action::Symbol, pkgs::AbstractVector{<:AbstractString}=String[])

Execute a Pkg mutation (`:add`, `:rm`, `:up`, `:resolve`, `:instantiate`, `:precompile`, `:gc`, `:status`)
with stdout, stderr, and Pkg IO redirected to `\$JULIA_SCIML_LOG_DIR/pkg-*.log` (default `<tempdir>/julia-sciml-logs`).
"""
function run_pkg(action::Symbol, pkgs::AbstractVector{<:AbstractString}=String[])
    log_dir = _log_dir()
    mkpath(log_dir)
    ts = Dates.format(now(), "yyyymmdd-HHMMSS")
    log_path = joinpath(log_dir, "pkg-$(action)-$(ts)-$(getpid()).log")

    if action == :status
        deps = _direct_deps()
        summary = join(["$(k)@$(something(v, "dev"))" for (k, v) in sort!(collect(deps); by=first)], ", ")
        msg = "Project deps ($(length(deps))): $(isempty(summary) ? "none" : summary)"
        println(msg)
        return msg
    end

    before = _direct_deps()
    t0 = time()

    try
        open(log_path, "w") do io
            redirect_stdio(stdout=io, stderr=io) do
                if action == :add
                    isempty(pkgs) && error("QuietPkg.add requires package names")
                    Pkg.add(collect(String, pkgs); io=io)
                elseif action == :rm
                    isempty(pkgs) && error("QuietPkg.rm requires package names")
                    Pkg.rm(collect(String, pkgs); io=io)
                elseif action == :up
                    isempty(pkgs) ? Pkg.update(; io=io) : Pkg.update(collect(String, pkgs); io=io)
                elseif action == :resolve
                    Pkg.resolve(; io=io)
                elseif action == :instantiate
                    Pkg.instantiate(; io=io)
                elseif action == :precompile
                    isempty(pkgs) ? Pkg.precompile(; io=io) : Pkg.precompile(collect(String, pkgs); io=io)
                elseif action == :gc
                    Pkg.gc(; io=io)
                else
                    error("Unsupported action: $action")
                end
            end
        end
    catch err
        tail = _tail_file(log_path, 15)
        println(stderr, "ERR [Pkg.$(action)]: $(sprint(showerror, err))\n--- log tail ($log_path) ---\n$tail")
        rethrow()
    end

    dt = round(time() - t0; digits=1)
    after = _direct_deps()
    delta = _format_delta(before, after)
    msg = "OK [Pkg.$(action)] ($(dt)s): $(delta) | log: $(log_path)"
    println(msg)
    return msg
end

add(pkgs::AbstractVector{<:AbstractString}) = run_pkg(:add, pkgs)
add(pkg::AbstractString) = run_pkg(:add, [pkg])
rm(pkgs::AbstractVector{<:AbstractString}) = run_pkg(:rm, pkgs)
rm(pkg::AbstractString) = run_pkg(:rm, [pkg])
up(pkgs::AbstractVector{<:AbstractString}=String[]) = run_pkg(:up, pkgs)
resolve() = run_pkg(:resolve)
instantiate() = run_pkg(:instantiate)
precompile(pkgs::AbstractVector{<:AbstractString}=String[]) = run_pkg(:precompile, pkgs)
gc() = run_pkg(:gc)
status() = run_pkg(:status)

end # module

if abspath(PROGRAM_FILE) == @__FILE__
    if isempty(ARGS)
        println(stderr, "Usage: julia --compile=min --startup-file=no --project=. quiet_pkg.jl <add|rm|up|resolve|instantiate|precompile|gc|status> [pkgs...]")
        exit(2)
    end
    QuietPkg.run_pkg(Symbol(ARGS[1]), ARGS[2:end])
end
