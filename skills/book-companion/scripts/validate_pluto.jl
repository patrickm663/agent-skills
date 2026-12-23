#!/usr/bin/env julia
# Usage: julia validate_pluto.jl [--expect-todos | --no-todos | --allow-todos] <notebook1.jl> [notebook2.jl ...]

using UUIDs

const HEADER_LINE = "### A Pluto.jl notebook ###"
const VERSION_RE = r"^# v\d+\.\d+\.\d+"
const CELL_RE = r"^# ╔═╡ ([0-9a-fA-F-]{36})$"
const ORDER_MARKER = "# ╔═╡ Cell order:"
const ORDER_ENTRY_RE = r"^# (?:╠═|╟─)([0-9a-fA-F-]{36})$"
const DISABLED_RE = r"^# ╠═╡\s*disabled\s*=\s*true\b"
const COMPOUND_ASSIGN_OPS = Set([
    :+=, :-=, :*=, :/=, :\=, :^=, :÷=, :%=, :&=, :|=, :⊻=, :>>>=, :>>=, :<<=,
])

function find_parse_errors!(errs::Vector{String}, ex)
    if ex isa Expr
        if ex.head === :error || ex.head === :incomplete
            parts = String[
                arg isa Exception ? String(strip(sprint(showerror, arg))) : string(arg)
                for arg in ex.args
            ]
            push!(errs, "$(ex.head): $(join(parts, " "))")
        else
            for arg in ex.args
                find_parse_errors!(errs, arg)
            end
        end
    end
    return errs
end

function flatten_toplevel!(out::Vector{Any}, ex)
    if ex isa LineNumberNode
        return out
    elseif ex isa Expr && ex.head === :toplevel
        for arg in ex.args
            flatten_toplevel!(out, arg)
        end
    else
        push!(out, ex)
    end
    return out
end

flatten_toplevel(ex) = flatten_toplevel!(Any[], ex)

function add_sym!(syms::Set{Symbol}, s)
    if s isa Symbol && s !== :_
        push!(syms, s)
    end
    return syms
end

function extract_func_name(sig)
    while sig isa Expr && (sig.head === :where || sig.head === :(::))
        isempty(sig.args) && return nothing
        sig = sig.args[1]
    end
    if sig isa Expr && sig.head === :call && !isempty(sig.args)
        callee = sig.args[1]
        if callee isa Symbol
            return callee
        elseif callee isa Expr && callee.head === :curly && !isempty(callee.args) && callee.args[1] isa Symbol
            return callee.args[1]
        end
    end
    return nothing
end

function extract_type_name(head)
    while head isa Expr && (head.head === :<: || head.head === :curly)
        isempty(head.args) && return nothing
        head = head.args[1]
    end
    return head isa Symbol ? head : nothing
end

function collect_lhs_vars!(syms::Set{Symbol}, lhs)
    if lhs isa Symbol
        add_sym!(syms, lhs)
    elseif lhs isa Expr
        if lhs.head === :(::) && !isempty(lhs.args)
            collect_lhs_vars!(syms, lhs.args[1])
        elseif lhs.head === :tuple || lhs.head === :parameters
            for arg in lhs.args
                if arg isa Expr && (arg.head === :kw || arg.head === :(=)) && !isempty(arg.args)
                    collect_lhs_vars!(syms, arg.args[1])
                else
                    collect_lhs_vars!(syms, arg)
                end
            end
        end
    end
    return syms
end

function is_bind_macro(mac)
    return mac === Symbol("@bind") ||
           (mac isa Expr && mac.head === :. && !isempty(mac.args) && mac.args[end] == QuoteNode(Symbol("@bind")))
end

const TODO_MSG_RE = r"^\s*TODO\b"i

function is_md_macro(mac)
    return mac === Symbol("@md_str") ||
           (mac isa Expr && mac.head === :. && !isempty(mac.args) && mac.args[end] == QuoteNode(Symbol("@md_str")))
end

function is_error_callee(callee)
    return callee === :error ||
           callee == GlobalRef(Base, :error) ||
           callee == GlobalRef(Core, :error) ||
           (callee isa Expr && callee.head === :. && !isempty(callee.args) && callee.args[end] == QuoteNode(:error))
end

function is_todo_arg(arg)
    if arg isa AbstractString
        return occursin(TODO_MSG_RE, arg)
    elseif arg isa Expr && arg.head === :string && !isempty(arg.args)
        first_chunk = arg.args[1]
        return first_chunk isa AbstractString && occursin(TODO_MSG_RE, first_chunk)
    end
    return false
end

function count_todo_stubs(ex)::Int
    ex isa Expr || return 0
    if ex.head === :macrocall && !isempty(ex.args)
        mac = ex.args[1]
        # Ignore Markdown literals (md"...") so prose mentioning error("TODO") doesn't trigger
        if is_md_macro(mac)
            return 0
        elseif mac == GlobalRef(Core, Symbol("@doc")) && length(ex.args) >= 4
            # Inspect only the documented expression, not the docstring itself
            return count_todo_stubs(ex.args[4])
        end
    elseif ex.head === :call && length(ex.args) >= 2 && is_error_callee(ex.args[1]) && is_todo_arg(ex.args[2])
        return 1
    end
    total = 0
    for arg in ex.args
        total += count_todo_stubs(arg)
    end
    return total
end

function collect_defined_symbols!(syms::Set{Symbol}, func_syms::Set{Symbol}, ex)
    ex isa Expr || return syms
    h = ex.head
    if h === :toplevel || h === :block
        for arg in ex.args
            collect_defined_symbols!(syms, func_syms, arg)
        end
    elseif h === :if || h === :elseif
        for arg in @view ex.args[2:end]
            collect_defined_symbols!(syms, func_syms, arg)
        end
    elseif h === :const
        !isempty(ex.args) && collect_defined_symbols!(syms, func_syms, ex.args[1])
    elseif h === :global
        for arg in ex.args
            if arg isa Symbol
                add_sym!(syms, arg)
            else
                collect_defined_symbols!(syms, func_syms, arg)
            end
        end
    elseif h === :(=)
        if !isempty(ex.args)
            lhs = ex.args[1]
            fname = extract_func_name(lhs)
            if fname !== nothing
                add_sym!(syms, fname)
                add_sym!(func_syms, fname)
            else
                collect_lhs_vars!(syms, lhs)
            end
        end
    elseif h in COMPOUND_ASSIGN_OPS
        if !isempty(ex.args) && ex.args[1] isa Symbol
            add_sym!(syms, ex.args[1])
        end
    elseif h === :function
        if length(ex.args) == 1 && ex.args[1] isa Symbol
            add_sym!(syms, ex.args[1])
            add_sym!(func_syms, ex.args[1])
        elseif length(ex.args) >= 2
            fname = extract_func_name(ex.args[1])
            if fname !== nothing
                add_sym!(syms, fname)
                add_sym!(func_syms, fname)
            end
        end
    elseif h === :macro
        if !isempty(ex.args)
            mname = ex.args[1] isa Symbol ? ex.args[1] : extract_func_name(ex.args[1])
            mname !== nothing && add_sym!(syms, Symbol("@", mname))
        end
    elseif h === :struct
        if length(ex.args) >= 2
            tname = extract_type_name(ex.args[2])
            tname !== nothing && add_sym!(syms, tname)
        end
    elseif h === :abstract || h === :primitive
        if !isempty(ex.args)
            tname = extract_type_name(ex.args[1])
            tname !== nothing && add_sym!(syms, tname)
        end
    elseif h === :module
        if length(ex.args) >= 2 && ex.args[2] isa Symbol
            add_sym!(syms, ex.args[2])
        end
    elseif h === :macrocall && !isempty(ex.args)
        mac = ex.args[1]
        if mac == GlobalRef(Core, Symbol("@doc")) && length(ex.args) >= 4
            collect_defined_symbols!(syms, func_syms, ex.args[4])
        elseif is_bind_macro(mac) && length(ex.args) >= 3 && ex.args[3] isa Symbol
            add_sym!(syms, ex.args[3])
        end
    end
    return syms
end

function validate_notebook(
    path::AbstractString;
    expect_todos::Bool=false,
    no_todos::Bool=false,
    allow_todos::Bool=false,
)
    errors = String[]
    isfile(path) || return (["File not found: $path"], 0)

    lines = readlines(path)
    isempty(lines) && return (["File is empty."], 0)

    lines[1] == HEADER_LINE ||
        push!(errors, "Missing '$HEADER_LINE' on line 1.")
    (length(lines) >= 2 && occursin(VERSION_RE, lines[2])) ||
        push!(errors, "Missing Pluto version header '# v0.x.y' on line 2.")

    body_ids = String[]
    order_ids = String[]
    cell_blocks = Tuple{String, String, Bool}[]
    current_id = nothing
    current_lines = String[]
    in_order = false
    found_order = false

    function flush_cell!()
        if current_id !== nothing
            is_disabled = any(l -> occursin(DISABLED_RE, l), current_lines)
            push!(cell_blocks, (current_id, join(current_lines, "\n"), is_disabled))
            current_id = nothing
            empty!(current_lines)
        end
    end

    for (lineno, line) in enumerate(lines)
        if line == ORDER_MARKER && !in_order
            flush_cell!()
            in_order = true
            found_order = true
            continue
        end

        if !in_order
            m = match(CELL_RE, line)
            if m !== nothing
                flush_cell!()
                id = lowercase(m.captures[1])
                tryparse(UUID, id) === nothing &&
                    push!(errors, "Line $lineno: Invalid UUID '$id'.")
                push!(body_ids, id)
                current_id = id
            elseif current_id !== nothing
                push!(current_lines, line)
            end
        else
            isempty(strip(line)) && continue
            m = match(ORDER_ENTRY_RE, line)
            if m === nothing
                push!(errors, "Line $lineno: Malformed cell order entry '$line'.")
            else
                id = lowercase(m.captures[1])
                tryparse(UUID, id) === nothing &&
                    push!(errors, "Line $lineno: Invalid UUID in Cell order '$id'.")
                push!(order_ids, id)
            end
        end
    end

    flush_cell!()

    if !found_order
        push!(errors, "Missing '$ORDER_MARKER' footer.")
    end

    isempty(body_ids) && push!(errors, "Notebook contains no cell delimiters.")

    # Duplicate UUID checks
    seen_body = Set{String}()
    for id in body_ids
        id in seen_body && push!(errors, "Duplicate cell UUID in body: $id")
        push!(seen_body, id)
    end

    seen_order = Set{String}()
    for id in order_ids
        id in seen_order && push!(errors, "Duplicate cell UUID in Cell order: $id")
        push!(seen_order, id)
    end

    # Body vs. Cell order consistency
    for id in setdiff(seen_body, seen_order)
        push!(errors, "Cell UUID in body missing from Cell order: $id")
    end
    for id in setdiff(seen_order, seen_body)
        push!(errors, "Cell UUID in Cell order has no body cell: $id")
    end

    # Per-cell syntax, single-expression, top-level symbol collision, and TODO stub checks
    symbol_cells = Dict{Symbol, Vector{String}}()
    func_symbols = Set{Symbol}()
    todo_count = 0
    for (id, code, is_disabled) in cell_blocks
        ast = Meta.parseall(code)
        cell_errs = String[]
        find_parse_errors!(cell_errs, ast)
        if !isempty(cell_errs)
            for e in cell_errs
                push!(errors, "Cell $id parse failure -> $e")
            end
        else
            top_exprs = flatten_toplevel(ast)
            if length(top_exprs) > 1
                push!(errors, "Cell $id has $(length(top_exprs)) top-level expressions; wrap in begin ... end for Pluto.")
            end
            if !is_disabled
                defs = Set{Symbol}()
                cell_funcs = Set{Symbol}()
                collect_defined_symbols!(defs, cell_funcs, ast)
                for sym in defs
                    cells = get!(symbol_cells, sym, String[])
                    push!(cells, id)
                end
                union!(func_symbols, cell_funcs)
                todo_count += count_todo_stubs(ast)
            end
        end
    end

    for sym in sort!(collect(keys(symbol_cells)))
        cells = symbol_cells[sym]
        if length(cells) > 1
            hint = if sym in func_symbols
                " (Pluto forbids splitting methods of the same function across cells; wrap all methods in one begin ... end block.)"
            else
                " (Pluto requires each top-level symbol to be assigned in only one cell.)"
            end
            push!(errors, "Multiple top-level definitions for symbol '$sym' across cells: $(join(cells, ", "))$hint")
        end
    end

    # TODO stub policy checks
    is_solution_file = endswith(lowercase(basename(path)), "_sol.jl")
    enforce_no_todos = no_todos || (is_solution_file && !allow_todos)
    if enforce_no_todos && todo_count > 0
        kind = is_solution_file ? "Solution notebook" : "Notebook"
        push!(errors, "$kind still contains $todo_count active error(\"TODO\") stub(s).")
    end
    if expect_todos && todo_count == 0
        push!(errors, "Expected at least one active error(\"TODO\") stub, but found 0.")
    end

    # Full-file syntax check
    full_errs = String[]
    find_parse_errors!(full_errs, Meta.parseall(join(lines, "\n")))
    for e in full_errs
        push!(errors, "Whole-file parse failure -> $e")
    end

    return (errors, todo_count)
end

function main(args)
    expect_todos = false
    no_todos = false
    allow_todos = false
    paths = String[]

    for arg in args
        if arg == "--expect-todos"
            expect_todos = true
        elseif arg == "--no-todos"
            no_todos = true
        elseif arg == "--allow-todos"
            allow_todos = true
        elseif startswith(arg, "-")
            println(stderr, "Unknown flag: $arg")
            println(stderr, "Usage: julia validate_pluto.jl [--expect-todos | --no-todos | --allow-todos] <notebook1.jl> [notebook2.jl ...]")
            exit(2)
        else
            push!(paths, arg)
        end
    end

    if isempty(paths)
        println(stderr, "Usage: julia validate_pluto.jl [--expect-todos | --no-todos | --allow-todos] <notebook1.jl> [notebook2.jl ...]")
        exit(2)
    end
    if expect_todos && no_todos
        println(stderr, "Cannot combine --expect-todos and --no-todos.")
        exit(2)
    end

    any_failed = false
    for path in paths
        errs, todo_count = validate_notebook(
            path;
            expect_todos=expect_todos,
            no_todos=no_todos,
            allow_todos=allow_todos,
        )
        if isempty(errs)
            println("OK: $path passed Pluto structure and syntax checks ($todo_count TODO stub(s)).")
        else
            any_failed = true
            println(stderr, "FAIL: $path")
            for e in errs
                println(stderr, "  - ", e)
            end
        end
    end
    exit(any_failed ? 1 : 0)
end

main(ARGS)
