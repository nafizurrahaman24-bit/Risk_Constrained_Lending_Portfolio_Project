# Source data and input validation

## Archived sources

The unchanged Bangladesh Bank source PDFs are stored in `data/raw/`. Their SHA-256 digests and URLs are recorded in `source_log.csv`. Table 3.9 and Tables 3.12-3.13 were visually checked on PDF pages 28 and 32 of Scheduled Banks Statistics. Table 5 was visually checked on PDF page 9 of the June 2026 Banking Sector Update.

## Transcription and units

- June 2026 Table 5 inputs are in `table5_risk_and_shares_june_2026.csv`.
- June 2025, March 2026, and June 2026 Table 5 snapshots are in `table5_risk_history.csv`.
- Table 3.12 and Table 3.13 rates are annualized percentages in `table312_deposit_rate_june_2026.csv` and `table313_rates_june_2026.csv`.
- Table 3.9 loan balances and component shares are in `table39_balances_june_2026.csv`, with balances in BDT crore and shares in percent.
- `src/build_inputs.py` rebuilds model inputs and the derived Industry rate and checks the source mappings and cross-table totals.
- The model preserves percentage-point units. Portfolio shares and classified-loan ratios are divided by 100 when used as fractions in calculations.

## Reproducible checks

Run `python src/build_inputs.py` from the project root. The builder enforces the following checks:

1. The mapping defines eight unique model groups and eight unique Table 5 source categories.
2. June 2026 mapped loan shares sum to 100.0000%.
3. The June 2026 reconstructed classified-loan ratio is 33.2034%, compared with the published total of 33.2%; the 0.0034-point difference is consistent with source rounding.
4. The share-weighted June 2026 lending rate is within 0.02 points of the published All loans and advances rate.
5. The Table 3.9 Industry component shares are within 0.05 points of the Table 5 Industry share.
6. Each June 2025, March 2026, and June 2026 Table 5 snapshot has eight unique groups, shares summing to 100%, and a reconstructed classified-loan ratio within 0.11 points of its published total.
7. The June 2026 historical snapshot exactly matches the current June 2026 Table 5 input by group.

## Derived values

- The volume-weighted Industry rate is 12.413232%, from the 12.37% term rate and BDT 451,426.02 crore balance (56.767809% weight), plus the 12.47% working-capital rate and BDT 343,788.78 crore balance (43.232191% weight).
- The share-weighted lending rate is 12.134032%; the difference from the published 12.13% all-loans rate is 0.0040 points, consistent with source rounding.
- The Table 3.9 Industry component shares are 43.97% (24.96% term plus 19.01% working capital); the difference from Table 5's 44.0% Industry share is 0.03 points.

Rounded source values can produce small differences from published totals. Classified-loan ratios are stock-based rough risk proxies for new lending; they are not borrower default probabilities, realized non-accrual rates, or expected losses.
