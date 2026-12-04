# Project Overview

## Purpose

This independent project demonstrates a transparent linear-programming workflow for a normalized lending-portfolio allocation problem using public Bangladesh Bank data.

## Method

Portfolio shares across eight economic-purpose groups are decision variables. The objective maximizes an illustrative lending-rate spread proxy. The constraints enforce a 100% portfolio total, a weighted classified-loan-ratio ceiling, and a maximum share for any one group. Separate sensitivities show how 1% and 2% minimum allocations to every group affect the solution.

A zero-yield classified-balance sensitivity changes the objective to lending rate multiplied by one minus the classified-loan ratio. This rough proxy for non-accrual changes the optimum to 50% Consumer Finance and 50% Other Institutional Loan, with a 3.6299-point effective spread proxy versus 1.8272 points for the observed mix. The classified-loan ratio is not a forecast of default or actual interest recognition.

When this zero-yield objective is combined with caps at twice each group's observed share (subject to the general 50% cap), the solution becomes 50.0% Industry, 18.2% Consumer Finance, 13.2% Construction, 8.6% Agriculture, 5.2% Trade and Commerce, 3.8% Other Institutional Loan, and 1.0% Transport. Its effective spread proxy is 2.3615 points, and its classified-loan-ratio proxy is 27.2716%, below the 33.3% ceiling. The 2× limits are illustrative guardrails, not bank policy.

Industry's single model rate is derived by weighting the published term-loan and working-capital rates by their corresponding reported loan balances.

## Main result

With the illustrative 33.3% risk ceiling and 50% per-group exposure cap, the full-rate solution assigns 50.0% to Industry, 31.8471% to Agriculture, Fishing and Forestry, and 18.1529% to Trade and Commerce. Its spread proxy is 6.1065 percentage points. The observed-share benchmark is 5.9240 points; an equal-share benchmark is 4.8029 points.

At that base solution, the local HiGHS dual values are 0.0280 spread points per additional percentage point of risk ceiling and 0.0024 spread points per one-point increase in the uniform group cap. The risk-ceiling frontier is evaluated from 20% to 42% in one-point steps and plateaus near 39%.

An additional realism sensitivity caps every group at twice its observed share. Historical risk/share sensitivities use June 2025, March 2026, and June 2026 Table 5 columns while holding lending rates fixed at June 2026 levels.

## Reproducibility

Run `python src/build_inputs.py` followed by `python src/run_analysis.py` from the project root. Detailed data checks are in `data/processed/validation_report.md`, and scenario results are in `outputs/results_summary.md`.

## Limits

The results use system-level rates and existing classified-loan ratios. They do not estimate a specific lender's profit, new-loan default probabilities, or expected credit loss. Scenario limits are chosen for illustration.
