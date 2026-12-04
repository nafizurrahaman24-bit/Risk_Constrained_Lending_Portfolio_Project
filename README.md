# Risk-Constrained Lending Portfolio Allocation

An independent, reproducible quantitative project on allocating a normalized lending portfolio across economic-purpose groups using public aggregate data from Bangladesh Bank.

## Key finding and caveat

With a zero-yield classified-balance objective and a cap at twice each group's observed share, the allocation becomes Industry 50.0%, Consumer Finance 18.2%, Construction 13.2%, Agriculture 8.6%, Trade and Commerce 5.2%, Other Institutional Loan 3.8%, and Transport 1.0%. Its effective spread proxy is 2.3615 percentage points versus 1.8272 points for the observed mix; its classified-loan-ratio proxy is 27.2716%, below the 33.3% ceiling. The classified-loan ratio is a rough stock-based proxy for new lending, not a measured default or interest-recognition rate.

## Preview

![Observed and optimized base allocation](outputs/base_allocation_comparison.svg)

![Risk-ceiling frontier](outputs/risk_ceiling_frontier.svg)

## Project question

How should a normalized portfolio be allocated across eight economic-purpose groups to maximize an illustrative lending-rate spread proxy while respecting a weighted classified-loan-ratio ceiling and per-group exposure caps?

## Data and period

The base snapshot is 30 June 2026. Bangladesh Bank Scheduled Banks Statistics provides the All Banks deposit and purpose-wise lending rates. The June 2026 Banking Sector Update provides purpose-group loan shares and classified-loan ratios.

The model uses eight groups: Agriculture, Fishing and Forestry; Construction; Consumer Finance; Industry; Miscellaneous; Other Institutional Loan; Trade and Commerce; and Transport. Their category mappings are in sector_mapping.csv.

Bangladesh Bank reports two Industry lending rates. The project combines the June 2026 term-loan rate of 12.37% and working-capital rate of 12.47% using the corresponding Table 3.9 balances of BDT 451,426.02 crore and BDT 343,788.78 crore. This produces a derived rate of 12.413232%; it is not a rate published as an Industry total.

## Model

For each group s, w_s is its share of the normalized portfolio, r_s its lending rate, d the All Banks average deposit rate, and q_s its classified-loan ratio in percent.

The full-rate base objective maximizes sum_s w_s * (r_s - d), subject to:

- sum_s w_s = 1
- sum_s q_s * w_s <= Q
- l_s <= w_s <= u_s, where u_s is the general exposure cap or a group-specific realism cap and l_s is zero except in the diversification-floor sensitivities

The zero-yield sensitivity instead replaces r_s with r_s * (1 - q_s / 100). It leaves the risk constraint unchanged. Classified-loan ratios are not forecasts of non-accrual.

The LP is implemented with SciPy linprog and HiGHS. The common deposit-rate term shifts the reported spread but does not change the maximizing allocation because all portfolio shares sum to one.

## Scenario settings

These are illustrative model settings, not rules or recommendations from a bank:

- Base risk ceiling: 33.3%.
- Base maximum exposure in any one group: 50%.
- Risk-ceiling frontier: 20% to 42% in one-point increments, plus the 33.3% base case.
- Exposure-cap sensitivity: 40%, 50%, and 60%.
- Risk stress: multiply each classified-loan ratio by 1.0, 1.1, and 1.2.
- Industry-rate sensitivity: term-loan, volume-weighted, and working-capital rates.
- Diversification-floor sensitivity: require every group to receive at least 1% or 2%.
- Realism bound: cap each group at twice its June 2026 observed share, subject to the general 50% cap.
- Combined sensitivity: apply the zero-yield classified-balance objective and the 2× observed-share cap together.
- Historical risk/share sensitivity: use June 2025, March 2026, and June 2026 Table 5 snapshots while holding lending rates at June 2026 levels.

Values and rationale are recorded in assumptions.csv.

## Main result

The base solution allocates 50.0% to Industry, 31.8471% to Agriculture, Fishing and Forestry, and 18.1529% to Trade and Commerce. Other groups receive zero under this linear objective and these constraints. The spread proxy is 6.1065 percentage points, compared with 5.9240 points for the observed June 2026 mix and 4.8029 points for an equal-share benchmark.

The selected 33.3% risk ceiling and 50% Industry cap both bind. These results are conditional on the model's inputs and scenario choices.

At the base solution, the HiGHS dual values imply that one additional percentage point of risk ceiling is worth 0.0280 percentage points of spread proxy. A one-point increase in the uniform group cap is worth 0.0024 points locally. These are local shadow prices at the base solution; they change when the active constraints change.

With the zero-yield classified-balance assumption, the solution becomes 50% Consumer Finance and 50% Other Institutional Loan. Its classified-loan ratio proxy is 9.85%, so the 33.3% ceiling is slack. The observed June 2026 mix has an effective spread proxy of 1.8272 points under that same assumption.

Combining the zero-yield objective with the 2× observed-share cap gives a 2.3615-point effective spread proxy and a 27.2716% classified-loan-ratio proxy. Trade and Commerce falls from its 32.8% observed share to 5.2%, reflecting its 44.1% classified-loan ratio. The 2× bounds are an illustrative guardrail, not a bank policy.

See the preview above for the base allocation and risk-ceiling frontier figures.

## Interpretation limits

- Classified-loan ratios describe the existing loan stock. They are not forward-looking probabilities of default for new loans and do not estimate expected credit loss.
- Bangladesh Bank data are system-wide aggregates, not data for a particular lender or borrower.
- The spread proxy excludes operating expenses, provisions, capital and liquidity costs, fees, and borrower risk differences. It is not bank profit.
- The risk ceilings, concentration caps, and risk multipliers are illustrative assumptions.
- Source values are rounded, so small arithmetic differences are expected.
- This single-period LP does not forecast loan demand, economic conditions, or future defaults.

## Reproduce the analysis

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Then on any platform:

```bash
python -m pip install -r requirements.txt
python src/build_inputs.py
python src/run_analysis.py
```

The input builder combines the transcribed source tables and checks category coverage, shares, reconstructed classified-loan ratios, weighted lending rates, current-versus-historical consistency, and the Table 3.9 Industry-share cross-check before writing model inputs. The analysis then regenerates scenario tables and SVG figures. Historical Table 5 sensitivities reuse June 2026 lending rates to isolate changes in observed shares and classified-loan ratios. Python 3.10 or newer is required.

## Contents

- data/raw/ — unchanged public Bangladesh Bank source PDFs.
- data/processed/ — transcribed source tables for all three Table 5 snapshots, model inputs, derived Industry rate, and validation report.
- src/optimize.py — linear-programming formulation and solver wrapper.
- src/build_inputs.py — rebuilds model inputs and derived Industry rate from the transcribed source tables.
- src/run_analysis.py — scenario analysis, benchmarks, constraint audit, and SVG figure generation.
- outputs/ — allocations, scenario results, validation, and generated SVG figures.
- assumptions.csv — scenario values and rationale.
- LICENSE — MIT terms for original project code and written materials; third-party source files excluded.
- source_log.csv — official source details, archive paths, retrieval date, and SHA-256 hashes.
- PROJECT_OVERVIEW.md — concise project description and results.

## Sources

- [Bangladesh Bank Scheduled Banks Statistics, April-June 2026, Table 3.9](https://www.bb.org.bd/pub/quaterly/schbanksta/sbs23apriljune2026.pdf#page=28)
- [Bangladesh Bank Scheduled Banks Statistics, April-June 2026, Tables 3.12-3.13](https://www.bb.org.bd/pub/quaterly/schbanksta/sbs23apriljune2026.pdf#page=32)
- [Bangladesh Bank Banking Sector Update, June 2026, Table 5](https://www.bb.org.bd/pub/quaterly/bsupdate/banking%20sector%20update%20june%202026.pdf#page=9)

## License

The MIT License covers the project's original code and written materials. Bangladesh Bank publications and their source data are third-party materials and are not relicensed by this project.
