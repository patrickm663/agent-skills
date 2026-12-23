# Julia + Pluto.jl Mode Reference

Load this reference when `learner.mode` is `julia-pluto`.

## Notebook File Structure Rules

1. **Header:** Line 1 must be `### A Pluto.jl notebook ###` and Line 2 must be `# v0.x.y` matching the user's installed Pluto version.
2. **Cells & Ordering:**
   - Delimit every cell with `# ╔═╡ <uuid4>` using unique lowercase UUIDv4s.
   - End the file with `# ╔═╡ Cell order:` listing every body UUID **exactly once**:
     - `# ╠═<uuid4>` for visible code cells
     - `# ╟─<uuid4>` for folded cells (Markdown narrative, check cells, PlutoUI controls)
3. **Pluto Reactivity Constraints:**
   - Exactly **one top-level expression per cell**. Wrap multi-statement cells—and multiple methods of the same function—inside `begin ... end`.
   - Never define or reassign the same top-level symbol in two different cells.
   - Keep variable names clean and self-contained across cells to avoid reactive cycles.

## Package Management Choice

Choose one approach explicitly and stay consistent across units:

- **Shared `Project.toml` (recommended for multi-chapter textbooks):** Include `Pkg.activate("..")` in the setup cell to share one precompiled environment across chapters (this disables Pluto's built-in per-notebook package manager).
- **Standalone notebooks:** Omit `Pkg.activate(...)` so Pluto's built-in package manager resolves dependencies inside each notebook independently.

## Pending `TODO` Stub & Check-Cell Pattern

Place `error("TODO: ...")` inside stubbed exercise function bodies so the notebook opens cleanly without leaking the solution or triggering cascading red DAG errors. Pair each exercise with a folded (`# ╟─`) check cell that catches `TODO` as `"Pending"`:

```julia
# ╔═╡ 11111111-1111-4111-8111-111111111111
function harmonic_mean(a::Real, b::Real)
    error("TODO: return the harmonic mean of a and b")
end

# ╔═╡ 22222222-2222-4222-8222-222222222222
let
    try
        val = harmonic_mean(2.0, 6.0)
        if isapprox(val, 3.0; atol=1e-9)
            md"✅ **Pass:** `harmonic_mean(2.0, 6.0) ≈ 3.0`"
        else
            md"❌ **Fail:** Expected `3.0`, got `$val`."
        end
    catch e
        if e isa ErrorException && startswith(strip(e.msg), "TODO")
            md"⏳ **Pending:** Implement `harmonic_mean` above to run this check."
        else
            md"❌ **Error:** `$(sprint(showerror, e))`"
        end
    end
end
```

In `solutions/NN_<slug>_sol.jl`, replace every `error("TODO...")` stub with the full reference implementation so all check cells evaluate to `✅ Pass`.

## Validation Before Delivery

Run `scripts/validate_pluto.jl` on **both** the module and solution notebooks before declaring a unit ready, and fix any reported issues:

```bash
julia <skill-dir>/scripts/validate_pluto.jl modules/NN_<slug>.jl solutions/NN_<slug>_sol.jl
```

Validator behavior and flags:
- Files ending in `_sol.jl` automatically fail if any active `error("TODO...")` stub remains (pass `--allow-todos` only if intentionally overriding).
- `--expect-todos`: fail if a module notebook contains zero active `TODO` stubs (useful for exercise-heavy units).
- `--no-todos`: enforce zero active `TODO` stubs on any file regardless of filename.
- Markdown cells (`md"..."`) mentioning `error("TODO")` in instructions are ignored by the AST checker.
