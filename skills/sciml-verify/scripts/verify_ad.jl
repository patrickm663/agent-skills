module SciMLVerify

using Dates
using LinearAlgebra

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

"""
    check_gradient(f, backend, x; rtol=1e-5, atol=1e-7)

Compare `DifferentiationInterface.gradient(f, backend, x)` against `AutoFiniteDifferences`
using central 5-point finite differences. Prints a 2-line summary and spills full per-index
diffs to a log file only on failure.
"""
function check_gradient(f, backend, x::AbstractArray{<:Real}; rtol::Real=1e-5, atol::Real=1e-7)
    @eval Main using DifferentiationInterface, FiniteDifferences
    DI = Base.invokelatest(getglobal, Main, :DifferentiationInterface)
    FD = Base.invokelatest(getglobal, Main, :FiniteDifferences)

    fd_backend = Base.invokelatest(DI.AutoFiniteDifferences; fdm=Base.invokelatest(FD.central_fdm, 5, 1))
    g_ad = Base.invokelatest(DI.gradient, f, backend, x)
    g_fd = Base.invokelatest(DI.gradient, f, fd_backend, x)

    n_bad = count(v -> isnan(v) || isinf(v), g_ad)
    abs_err = abs.(g_ad .- g_fd)
    rel_err = abs_err ./ max.(abs.(g_fd), atol)
    max_abs, idx_abs = findmax(abs_err)
    max_rel, idx_rel = findmax(rel_err)

    passed = (n_bad == 0) && all((abs_err .<= atol) .| (rel_err .<= rtol))
    status = passed ? "PASS" : "FAIL"

    println("AD_CHECK [$(status)] backend=$(typeof(backend)) len=$(length(x)) nan_inf=$(n_bad) max_abs=$(round(max_abs; sigdigits=3))@$(idx_abs) max_rel=$(round(max_rel; sigdigits=3))@$(idx_rel)")

    log_path = ""
    if !passed
        rows = ["idx\tad\tfd\tabs_err\trel_err"]
        for i in eachindex(g_ad)
            push!(rows, "$(i)\t$(g_ad[i])\t$(g_fd[i])\t$(abs_err[i])\t$(rel_err[i])")
        end
        log_path = _spill("ad-verify", join(rows, "\n"))
        println("Full gradient diff: $(log_path)")
    end
    return (; passed, max_abs, max_rel, n_bad, log_path)
end

"""
    check_sol(sol)

Verify a SciML solution has a successful retcode and finite values without printing the trajectory.
"""
function check_sol(sol)
    @eval Main using SciMLBase
    SB = Base.invokelatest(getglobal, Main, :SciMLBase)
    ok_code = Base.invokelatest(SB.successful_retcode, sol)
    n_nonfinite = 0
    for u in sol.u
        n_nonfinite += count(v -> !isfinite(v), u)
    end
    passed = ok_code && (n_nonfinite == 0)
    status = passed ? "PASS" : "FAIL"
    println("SOL_CHECK [$(status)] retcode=$(sol.retcode) n_steps=$(length(sol.t)) nonfinite=$(n_nonfinite)")
    return (; passed, retcode=sol.retcode, n_steps=length(sol.t), n_nonfinite)
end

"""
    check_convergence(prob, alg; reltols=(1e-6, 1e-8), abstol_scale=1e-2, kwargs...)

Solve `prob` at two tolerances and report final-state max deviation.
"""
function check_convergence(prob, alg; reltols=(1e-6, 1e-8), abstol_scale=1e-2, kwargs...)
    @eval Main using SciMLBase
    SB = Base.invokelatest(getglobal, Main, :SciMLBase)
    s1 = Base.invokelatest(SB.solve, prob, alg; reltol=reltols[1], abstol=reltols[1] * abstol_scale, save_everystep=false, kwargs...)
    s2 = Base.invokelatest(SB.solve, prob, alg; reltol=reltols[2], abstol=reltols[2] * abstol_scale, save_everystep=false, kwargs...)
    ok = Base.invokelatest(SB.successful_retcode, s1) && Base.invokelatest(SB.successful_retcode, s2)
    diff_inf = ok ? maximum(abs.(s1.u[end] .- s2.u[end])) : Inf
    println("CONV_CHECK [$(ok ? "OK" : "FAIL")] reltols=$(reltols) final_linf_diff=$(round(diff_inf; sigdigits=3)) retcodes=($(s1.retcode), $(s2.retcode))")
    return (; ok, diff_inf, retcodes=(s1.retcode, s2.retcode))
end

end # module
