# Julia and SciML workbench

- Use the target package's project for verification. Prefer the Julia MCP session for short iterations that benefit from warm compilation. A fresh Julia process can verify imports, precompilation and test isolation after source or dependency changes. Use the repository's own test command when it has one.
- Put verbose Julia and package diagnostics in logs. The bundled helpers use `JULIA_SCIML_LOG_DIR`, or `julia-sciml-logs` under the system temporary directory by default. For package operations, use [scripts/quiet_pkg.jl](scripts/quiet_pkg.jl) if the target project has no logging wrapper.
- Summarise solutions and arrays with return codes, dimensions, finite-value checks and small previews. Keep a reproducible RNG for stochastic checks and verify that the chosen AD backend supports the mutations in the differentiated path.
- Use quiet flags for downloads and dependency operations when available. Send progress bars, precompilation output and training logs to a task-specific log file. On failure, inspect the last 40 lines or search for relevant errors with `rg`.
- Use South African or British English in authored documents, reports, READMEs and papers. Preserve exact code identifiers and proper nouns. Favour clear, well-paced paragraphs in long-form technical writing.
