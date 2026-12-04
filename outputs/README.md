# Analysis outputs

Run `python src/build_inputs.py` and then `python src/run_analysis.py` from the project root to regenerate these files.

- `scenario_summary.csv` — all 41 risk, concentration, stress, objective, realism-bound, diversification, rate, combined-sensitivity, and historical-snapshot scenarios.
- `allocations_by_scenario.csv` — optimized group weights, effective yields, group caps, and input coefficients.
- `benchmark_comparison.csv` — observed-share and equal-share benchmark metrics under the full-rate objective.
- `benchmark_allocations.csv` — benchmark weights by group.
- `risk_limit_scenarios.csv` — dense 20%–42% risk-ceiling frontier, including the 33.3% base case.
- `risk_frontier_shadow_prices.csv` — HiGHS risk and uniform-cap dual values at each frontier point.
- `concentration_sensitivity.csv` — 40%, 50%, and 60% uniform group caps.
- `risk_stress_scenarios.csv` — 1.0, 1.1, and 1.2 classified-loan-ratio multipliers.
- `industry_rate_sensitivity.csv` — term, volume-weighted, and working-capital Industry rates.
- `diversification_floor_sensitivity.csv` — 1% and 2% minimum allocations to each group.
- `objective_sensitivity.csv` — full-rate and zero-yield classified-balance objective comparison.
- `observed_share_cap_sensitivity.csv` — group-specific caps at twice the observed June 2026 share.
- `combined_sensitivity.csv` — zero-yield objective combined with the 2× observed-share caps.
- `historical_snapshot_sensitivity.csv` — June 2025, March 2026, and June 2026 Table 5 risk/share snapshots, using June 2026 rates.
- `solution_validation.csv` — solver status and constraint audits for every scenario.
- `base_allocation_comparison.svg` — observed versus optimized base allocations.
- `risk_ceiling_frontier.svg` — dense optimal spread proxy frontier.
- `results_summary.md` — interpretation and key numeric results.
