# Model results

All 41 scenario runs terminated optimally. `solution_validation.csv` records the weight, risk, uniform-cap, group-cap, and minimum-floor audits for each run.

## Full-rate base case

The base model maximizes the lending-rate spread proxy with a 33.3% weighted classified-loan-ratio ceiling and a 50% general cap per group. Both are illustrative settings. The observed June 2026 mix has a reconstructed risk proxy of 33.2034% and a spread proxy of 5.9240 percentage points.

| Group | Optimized share |
|---|---:|
| Industry | 50.0000% |
| Agriculture, Fishing and Forestry | 31.8471% |
| Trade and Commerce | 18.1529% |
| All other groups | 0.0000% |

The risk ceiling binds at 33.3000%, as does the Industry cap. The optimized lending-rate proxy is 12.3165%; less the 6.21% All Banks deposit rate, the spread proxy is 6.1065 points. This calculation does not deduct provisions, operating costs, capital or liquidity costs, fees, or borrower-specific risk.

## Zero-yield classified-balance sensitivity

This alternative assumes each group's classified share earns zero interest, using effective yield `rate × (1 − classified ratio / 100)`. The classified-loan ratio is only a rough proxy for the new portfolio's non-accrual share; it is not direct interest-recognition data.

| Group | Optimized share |
|---|---:|
| Consumer Finance | 50.0000% |
| Other Institutional Loan | 50.0000% |
| All other groups | 0.0000% |

The ranking changes completely. The effective spread proxy is 3.6299 points, compared with 1.8272 points for the observed June 2026 mix. The optimized classified-loan ratio proxy is 9.85%, leaving 23.45 points of slack under the unchanged 33.3% ceiling. The risk ceiling has zero local shadow value in this scenario.

## Combined zero-yield and observed-share-cap sensitivity

This case combines the zero-yield classified-balance objective with the 2× observed-share cap, subject to the general 50% cap. The result avoids assigning half of the portfolio to Other Institutional Loan, which represents only 1.9% of observed system loans.

| Group | Optimized share |
|---|---:|
| Industry | 50.0000% |
| Consumer Finance | 18.1529% |
| Construction | 13.2163% |
| Agriculture, Fishing and Forestry | 8.5872% |
| Trade and Commerce | 5.1600% |
| Other Institutional Loan | 3.8000% |
| Transport | 1.0000% |
| Miscellaneous | 0.0000% |

The effective spread proxy is 2.3615 points, versus 1.8272 points for the observed June 2026 mix under the same objective. Its classified-loan-ratio proxy is 27.2716%, 6.0284 points below the unchanged 33.3% ceiling. Trade and Commerce falls from 32.8% observed share to 5.16%; its classified-loan ratio is 44.1%. The 2× limits are illustrative realism bounds, and the classified-loan ratio remains only a rough stock-based proxy for non-accrual on new loans. See `combined_sensitivity.csv`.

In this case, the exposure caps, not the risk ceiling, determine the allocation: the risk ceiling is slack and its shadow price is zero. Agriculture, Construction, Consumer Finance, Other Institutional Loan, and Transport reach their 2× observed-share caps. Industry reaches the general 50% cap, and Trade and Commerce receives the remaining 5.16%.

## Risk-ceiling frontier and shadow prices

| Risk ceiling | Optimal spread proxy |
|---:|---:|
| 20.0% | 5.5218 pp |
| 30.0% | 6.0099 pp |
| 33.3% | 6.1065 pp |
| 36.0% | 6.1822 pp |
| 38.0% | 6.2382 pp |
| 39.0% | 6.2466 pp |
| 40.0% | 6.2466 pp |
| 42.0% | 6.2466 pp |

The dense frontier uses one-point steps from 20% to 42% and includes the 33.3% base case. It flattens at about 39% as the 50% caps limit further reallocation.

At the base solution, the HiGHS local dual values are 0.028025 percentage points of spread per additional one percentage point of risk ceiling and 0.002383 points per one-point increase in the uniform group cap. Shadow prices are local and change when the set of binding constraints changes. See `risk_frontier_shadow_prices.csv`.

## Observed-share realism bound

To prevent small observed groups from receiving implausibly large shares, this case caps each group at twice its June 2026 observed share, also subject to the general 50% limit. This caps Transport at 1.0% and Miscellaneous at 1.6%, while Industry and Trade retain the 50% general cap. The spread proxy is 6.0341 points under the same 33.3% risk ceiling. See `observed_share_cap_sensitivity.csv` and its group allocation rows.

## Historical risk/share sensitivity

The model was re-solved using Table 5 risk ratios and observed shares from three dates. June 2026 lending and deposit rates are held constant to isolate the change in portfolio mix and classified-loan ratios; these are not historical return backtests.

| Table 5 snapshot | Reconstructed observed risk proxy | Optimized spread proxy | Observed-mix spread proxy |
|---|---:|---:|---:|
| June 2025 | 34.6611% | 6.0304 pp | 5.9027 pp |
| March 2026 | 32.7158% | 6.1026 pp | 5.9192 pp |
| June 2026 | 33.2034% | 6.1065 pp | 5.9240 pp |

The reconstructed snapshot risk proxies differ slightly from the published totals because source values are rounded.

## Other sensitivities

- Concentration cap: 6.0827 pp at 40%, 6.1065 pp at 50%, and 6.1303 pp at 60%. The observed portfolio is infeasible under the 40% cap because Industry accounts for 44.0%.
- Risk stress: a uniform 1.10 multiplier gives 6.0200 pp; 1.20 gives 5.9260 pp. These remain illustrative stress cases.
- Industry rate: 6.0849 pp with the 12.37% term rate, 6.1065 pp with the 12.413232% volume-weighted rate, and 6.1349 pp with the 12.47% working-capital rate.
- Diversification floors: requiring every group to receive 1% or 2% gives 6.0290 pp or 5.9516 pp, respectively, versus 6.1065 pp with no floor.

## Interpretation limits

All lending rates and risk ratios are system-wide historical averages. Classified-loan ratios describe existing loan stocks and serve as rough risk proxies for the allocation model. They do not forecast new-loan default probabilities or expected credit loss. The spread proxy is not bank profit, and the zero-yield case is a deliberately severe sensitivity rather than an accounting treatment estimate.
