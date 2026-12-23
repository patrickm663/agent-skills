#!/data/data/com.termux/files/usr/bin/env julia
"""Cold-process verification gate: ReTestItems (or Pkg.test) + optional Aqua.test_all.
Quiet on pass; prints concise failure summary + spill log path on error.
"""

using Dates
using Pkg
using TOML

function log_dir()::String
    override = get(ENV, "AGY_LOG_DIR", "")
    !isempty(override) && return override
    return joinpath(get(ENV, "TMPDIR", "/tmp"), "agy-logs")
end

function parse_args(args)
    run_aqua = false
    no_retest = false
    filter_str = ""
    for a in args
        if a == "--aqua"
            run_aqua = true
        elseif a == "--no-retest"
            no_retest = true
        elseif startswith(a, "--filter=")
            filter_str = split(a, "="; limit=2)[2]
        end
    end
    return (; run_aqua, no_retest, filter_str)
end

function project_pkg_name()::Union{String,Nothing}
    isfile("Project.toml") || return nothing
    data = TOML.parsefile("Project.toml")
    return get(data, "name", nothing)
end

function has_testitems()::Bool
    isdir("test") || return false
    for (root, _, fnames) in walkdir("test")
        for f in fnames
            endswith(f, ".jl") || continue
            occursin("@testitem", read(joinpath(root, f), String)) && return true
        end
    end
    return false
end

function main()
    opts = parse_args(ARGS)
    dir = log_dir()
    mkpath(dir)
    ts = Dates.format(now(), "yyyymmdd-HHMMSS")
    log_path = joinpath(dir, "cold-gate-$(ts)-$(getpid()).log")

    t0 = time()
    runner = "Pkg.test"
    aqua_status = "skipped"

    try
        open(log_path, "w") do io
            redirect_stdio(stdout=io, stderr=io) do
                use_retest = !opts.no_retest && has_testitems()
                if use_retest
                    try
                        @eval Main using ReTestItems
                        runner = "ReTestItems"
                        if isempty(opts.filter_str)
                            Main.ReTestItems.runtests(pwd())
                        else
                            Main.ReTestItems.runtests(pwd(); name=Regex(opts.filter_str))
                        end
                    catch err
                        if err isa ArgumentError && occursin("ReTestItems", string(err))
                            runner = "Pkg.test"
                            Pkg.test(; io=io)
                        else
                            rethrow()
                        end
                    end
                else
                    Pkg.test(; io=io)
                end

                if opts.run_aqua
                    pkg_name = project_pkg_name()
                    if pkg_name !== nothing
                        try
                            @eval Main using Aqua
                            @eval Main using $(Symbol(pkg_name))
                            Main.Aqua.test_all(getfield(Main, Symbol(pkg_name)))
                            aqua_status = "PASS"
                        catch err
                            if err isa ArgumentError && occursin("Aqua", string(err))
                                aqua_status = "not-installed"
                            else
                                aqua_status = "FAIL"
                                rethrow()
                            end
                        end
                    end
                end
            end
        end
    catch err
        dt = round(time() - t0; digits=1)
        lines = isfile(log_path) ? readlines(log_path) : String[]
        tail = join(lines[max(1, end - 24):end], "\n")
        println(stderr, "COLD_GATE [FAIL] runner=$(runner) aqua=$(aqua_status) ($(dt)s): $(sprint(showerror, err))")
        println(stderr, "--- log tail ($(log_path)) ---\n$(tail)")
        exit(1)
    end

    dt = round(time() - t0; digits=1)
    println("COLD_GATE [PASS] runner=$(runner) aqua=$(aqua_status) ($(dt)s) | log: $(log_path)")
end

main()
