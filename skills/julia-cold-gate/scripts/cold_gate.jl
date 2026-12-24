using Dates
using Pkg
using TOML

function log_dir()::String
    override = get(ENV, "JULIA_SCIML_LOG_DIR", get(ENV, "AGY_LOG_DIR", ""))
    !isempty(override) && return override
    return joinpath(tempdir(), "julia-sciml-logs")
end

function parse_args(args)
    run_aqua = false
    no_retest = false
    filter_str = ""
    for arg in args
        if arg == "--aqua"
            run_aqua = true
        elseif arg == "--no-retest"
            no_retest = true
        elseif startswith(arg, "--filter=")
            filter_str = split(arg, "="; limit=2)[2]
        else
            throw(ArgumentError("Unknown option: $arg"))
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
            (endswith(f, "_test.jl") || endswith(f, "_tests.jl")) || continue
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
                use_retest = !opts.no_retest && has_testitems() &&
                    Base.find_package("ReTestItems") !== nothing
                if !isempty(opts.filter_str) && !use_retest
                    error("--filter requires ReTestItems and discoverable test item files")
                end
                if use_retest
                    @eval Main using ReTestItems: ReTestItems, @testitem, @testsetup
                    retest = Base.invokelatest(getglobal, Main, :ReTestItems)
                    runner = "ReTestItems"
                    if isempty(opts.filter_str)
                        Base.invokelatest(retest.runtests, "test")
                    else
                        matches = item -> occursin(opts.filter_str, item.name)
                        Base.invokelatest(retest.runtests, matches, "test")
                    end
                else
                    Pkg.test(; io=io)
                end

                if opts.run_aqua
                    pkg_name = project_pkg_name()
                    if pkg_name === nothing
                        aqua_status = "unnamed-project"
                    elseif Base.find_package("Aqua") === nothing
                        aqua_status = "not-installed"
                    else
                        aqua_status = "FAIL"
                        @eval Main import Aqua
                        @eval Main import $(Symbol(pkg_name))
                        aqua = Base.invokelatest(getglobal, Main, :Aqua)
                        pkg = Base.invokelatest(getglobal, Main, Symbol(pkg_name))
                        Base.invokelatest(aqua.test_all, pkg)
                        aqua_status = "PASS"
                    end
                end
            end
        end
    catch err
        dt = round(time() - t0; digits=1)
        open(log_path, "a") do io
            println(io, sprint(showerror, err))
        end
        println(stderr, "COLD_GATE [FAIL] runner=$(runner) aqua=$(aqua_status) ($(dt)s) | log: $(log_path)")
        run(pipeline(`tail -n 25 $log_path`; stdout=stderr))
        exit(1)
    end

    dt = round(time() - t0; digits=1)
    println("COLD_GATE [PASS] runner=$(runner) aqua=$(aqua_status) ($(dt)s) | log: $(log_path)")
end

main()
