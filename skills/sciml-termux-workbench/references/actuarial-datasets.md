# Actuarial & CAS Datasets on Termux

Quick reference for loading non-life actuarial datasets cleanly within Termux RAM/precompile budgets.

## 1. CAS Loss Reserving Database (Schedule P, Meyers & Shi 2011)
- **Best for:** Paired Paid–Incurred reserving benchmarks with ground-truth held-out lower triangles ($10 \times 10$ complete squares: 55 upper-triangle cells $i+j \le 11$, 45 held-out lower-triangle cells $i+j > 11$).
- **Direct CSV URLs (~5 MB total across all 6 lines):**
  `https://www.casact.org/sites/default/files/2021-04/{ppauto_pos,comauto_pos,wkcomp_pos,medmal_pos,prodliab_pos,othliab_pos}.csv`
- **Critical schema invariants:**
  - Column suffixes vary by line (`_B` ppauto, `_C` comauto, `_D` wkcomp, `_F2` medmal, `_h1` othliab, `_R1` prodliab) — match columns by prefix (`IncurLoss`, `CumPaidLoss`, `BulkLoss`, `EarnedPremNet`, `EarnedPremDIR`).
  - `IncurLoss` includes `BulkLoss` (subjective IBNR). Always compute **Case Incurred** as `IncurLoss - BulkLoss` and **Case Reserves** as `(IncurLoss - BulkLoss) - CumPaidLoss`.
  - Files use CRLF (`\r\n`) endings and quoted `GRNAME` fields containing commas; a 25-line pure-Julia parser avoids `CSV.jl`/`DataFrames.jl` compile overhead.

## 2. `patrickm663/RDatasets.jl` (`CASdatasets` Bundle)
- **Best for:** French Motor (`freMTPL2freq.rda`, `freMTPL2sev.rda`) and 200+ classic `CASdatasets` `.rda` files (including single triangles such as `fretri1auto9605`, `austri1autoBI7895`, `usworkcomptri8807`, `usautotri9504`).
- **Termux caveat:** Installing the full package clones ~200+ MB of `.rda` files and pulls `DataFrames`, `CSV`, `RData`, `CodecBzip2`, and `CodecXz`. When only 1–2 datasets are needed, fetch individual `.rda` files directly via raw GitHub URLs (`https://raw.githubusercontent.com/patrickm663/RDatasets.jl/master/data/CASdatasets/<name>.rda`), or pull `freMTPL2` from OpenML (IDs `41214` / `41215`).
