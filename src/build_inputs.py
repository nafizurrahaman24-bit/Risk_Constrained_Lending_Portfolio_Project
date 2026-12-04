from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TABLE5_PATH = PROCESSED / "table5_risk_and_shares_june_2026.csv"
TABLE312_PATH = PROCESSED / "table312_deposit_rate_june_2026.csv"
TABLE313_PATH = PROCESSED / "table313_rates_june_2026.csv"
TABLE39_PATH = PROCESSED / "table39_balances_june_2026.csv"
HISTORY_PATH = PROCESSED / "table5_risk_history.csv"
MAPPING_PATH = ROOT / "sector_mapping.csv"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def index_unique(
    rows: list[dict[str, str]], key: str, source_name: str
) -> dict[str, dict[str, str]]:
    indexed: dict[str, dict[str, str]] = {}
    for row in rows:
        value = row[key].strip()
        if value in indexed:
            raise ValueError(f"Duplicate {key} value {value!r} in {source_name}")
        indexed[value] = row
    return indexed


def fmt(value: float, digits: int = 6) -> str:
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_inputs() -> dict[str, float]:
    table5_rows = read_csv(TABLE5_PATH)
    table312_rows = read_csv(TABLE312_PATH)
    table313_rows = read_csv(TABLE313_PATH)
    table39_rows = read_csv(TABLE39_PATH)
    history_rows = read_csv(HISTORY_PATH)
    mapping_rows = read_csv(MAPPING_PATH)

    risk_rows = {
        row["official_group"]: row
        for row in table5_rows
        if row["official_group"].strip().lower() != "total"
    }
    risk_total_rows = [
        row for row in table5_rows if row["official_group"].strip().lower() == "total"
    ]
    if len(risk_total_rows) != 1:
        raise ValueError("Table 5 must contain exactly one Total row")
    rate_rows = index_unique(
        table313_rows, "official_rate_category", "Table 3.13 transcription"
    )
    balance_rows = index_unique(
        table39_rows, "official_economic_purpose", "Table 3.9 transcription"
    )

    deposit_rows = [
        row
        for row in table312_rows
        if row["bank_group"].strip().lower() == "all banks"
        and row["deposit_category"].strip().lower() == "all deposits"
    ]
    if len(deposit_rows) != 1:
        raise ValueError("Table 3.12 must contain one All banks / All deposits rate")
    deposit_rate = float(deposit_rows[0]["weighted_average_deposit_rate_percent"])

    if (
        len(mapping_rows) != 8
        or len({r["model_group"] for r in mapping_rows}) != 8
        or len({r["banking_sector_update_table5_label"] for r in mapping_rows}) != 8
    ):
        raise ValueError("sector_mapping.csv must define eight unique model groups and source categories")

    history_by_snapshot: dict[str, list[dict[str, str]]] = {}
    history_totals: dict[str, dict[str, str]] = {}
    mapped_history_labels = {
        row["banking_sector_update_table5_label"] for row in mapping_rows
    }
    for row in history_rows:
        snapshot = row["snapshot"].strip()
        if row["official_group"].strip().lower() == "total":
            if snapshot in history_totals:
                raise ValueError(f"Duplicate Table 5 Total row for {snapshot}")
            history_totals[snapshot] = row
        else:
            history_by_snapshot.setdefault(snapshot, []).append(row)
    expected_snapshots = {"2025-06", "2026-03", "2026-06"}
    if set(history_by_snapshot) != expected_snapshots or set(history_totals) != expected_snapshots:
        raise ValueError("Historical Table 5 must contain June 2025, March 2026, and June 2026 snapshots")
    for snapshot, rows in history_by_snapshot.items():
        if len(rows) != 8 or {row["official_group"] for row in rows} != mapped_history_labels:
            raise ValueError(f"Historical Table 5 snapshot {snapshot} has missing or duplicate categories")
        share_total = sum(float(row["loan_share_percent"]) for row in rows)
        reconstructed_risk = sum(
            float(row["loan_share_percent"])
            * float(row["classified_loan_ratio_percent"])
            / 100.0
            for row in rows
        )
        published_total = history_totals[snapshot]
        if abs(share_total - float(published_total["loan_share_percent"])) > 0.11:
            raise ValueError(f"Historical Table 5 shares do not match the {snapshot} total")
        if abs(reconstructed_risk - float(published_total["classified_loan_ratio_percent"])) > 0.11:
            raise ValueError(f"Historical Table 5 risk proxy does not match the {snapshot} total")

    current_history = {
        row["official_group"]: row
        for row in history_by_snapshot["2026-06"]
    }
    for group, current_row in risk_rows.items():
        history_row = current_history.get(group)
        if history_row is None or any(
            abs(float(history_row[column]) - float(current_row[column])) > 1e-9
            for column in ("loan_share_percent", "classified_loan_ratio_percent")
        ):
            raise ValueError(f"June 2026 risk history does not match the current Table 5 input for {group}")

    output_rows: list[dict[str, str]] = []
    industry_calculation: list[dict[str, str]] = []
    for mapping in mapping_rows:
        group = mapping["model_group"]
        risk_source = mapping["banking_sector_update_table5_label"]
        if risk_source not in risk_rows:
            raise ValueError(f"Missing Table 5 category {risk_source!r} for {group!r}")
        risk_row = risk_rows[risk_source]
        share_pct = float(risk_row["loan_share_percent"])
        risk_pct = float(risk_row["classified_loan_ratio_percent"])
        rate_label = mapping["scheduled_banks_statistics_table3_13_rate_label"]
        treatment = mapping["rate_treatment"].strip().lower()

        if treatment == "direct":
            if rate_label not in rate_rows:
                raise ValueError(f"Missing Table 3.13 category {rate_label!r} for {group!r}")
            rate_pct = float(rate_rows[rate_label]["all_banks_loan_rate_percent"])
            rate_basis = "Direct Table 3.13 All banks rate"
        elif treatment.startswith("balance-weighted"):
            term_rate = float(rate_rows["Industry: Term loan"]["all_banks_loan_rate_percent"])
            working_rate = float(
                rate_rows["Industry: Working capital financing"]["all_banks_loan_rate_percent"]
            )
            term_balance = float(balance_rows["Industry: Term loan"]["loan_balance_BDT_crore"])
            working_balance = float(
                balance_rows["Industry: Working capital financing"]["loan_balance_BDT_crore"]
            )
            total_balance = term_balance + working_balance
            if total_balance <= 0:
                raise ValueError("Industry component balances must sum to a positive value")
            term_weight = term_balance / total_balance
            working_weight = working_balance / total_balance
            rate_pct = term_rate * term_weight + working_rate * working_weight
            rate_basis = "Derived volume-weighted Table 3.13 rates using Table 3.9 balances"
            industry_calculation.extend(
                [
                    {
                        "industry_component": "Term loan",
                        "rate_percent": fmt(term_rate, 2),
                        "loan_balance_BDT_crore": fmt(term_balance, 2),
                        "balance_weight": fmt(term_weight),
                        "balance_weight_percent": fmt(term_weight * 100),
                    },
                    {
                        "industry_component": "Working capital financing",
                        "rate_percent": fmt(working_rate, 2),
                        "loan_balance_BDT_crore": fmt(working_balance, 2),
                        "balance_weight": fmt(working_weight),
                        "balance_weight_percent": fmt(working_weight * 100),
                    },
                    {
                        "industry_component": "Weighted Industry rate",
                        "rate_percent": fmt(rate_pct),
                        "loan_balance_BDT_crore": fmt(total_balance, 2),
                        "balance_weight": "1",
                        "balance_weight_percent": "100",
                    },
                ]
            )
        else:
            raise ValueError(f"Unsupported rate treatment {mapping['rate_treatment']!r}")

        output_rows.append(
            {
                "model_group": group,
                "loan_share_percent": risk_row["loan_share_percent"],
                "classified_loan_ratio_percent": risk_row[
                    "classified_loan_ratio_percent"
                ],
                "loan_rate_percent": fmt(rate_pct),
                "all_banks_deposit_rate_percent": fmt(deposit_rate, 2),
                "spread_proxy_percentage_points": fmt(rate_pct - deposit_rate),
                "loan_rate_basis": rate_basis,
            }
        )

    share_total = sum(float(row["loan_share_percent"]) for row in output_rows)
    if abs(share_total - 100.0) > 0.11:
        raise ValueError(f"Mapped loan shares total {share_total:.4f}%, not 100%")

    reconstructed_risk = sum(
        float(row["loan_share_percent"])
        * float(row["classified_loan_ratio_percent"])
        / 100.0
        for row in output_rows
    )
    published_risk = float(risk_total_rows[0]["classified_loan_ratio_percent"])
    if abs(reconstructed_risk - published_risk) > 0.1:
        raise ValueError(
            f"Reconstructed classified-loan ratio {reconstructed_risk:.4f}% "
            f"does not match Table 5 total {published_risk:.4f}%"
        )

    all_loans_rate = float(rate_rows["All loans and advances"]["all_banks_loan_rate_percent"])
    reconstructed_rate = sum(
        float(row["loan_share_percent"]) * float(row["loan_rate_percent"]) / 100.0
        for row in output_rows
    )
    if abs(reconstructed_rate - all_loans_rate) > 0.02:
        raise ValueError(
            f"Share-weighted lending rate {reconstructed_rate:.4f}% "
            f"does not closely match Table 3.13 All loans rate {all_loans_rate:.4f}%"
        )

    industry_component_share = sum(
        float(balance_rows[name]["loan_share_percent"])
        for name in ("Industry: Term loan", "Industry: Working capital financing")
    )
    published_industry_share = float(risk_rows["Industry"]["loan_share_percent"])
    if abs(industry_component_share - published_industry_share) > 0.05:
        raise ValueError(
            f"Table 3.9 Industry component shares ({industry_component_share:.4f}%) "
            f"do not match Table 5 Industry share ({published_industry_share:.4f}%)"
        )

    write_csv(
        PROCESSED / "model_inputs_june_2026.csv",
        output_rows,
        list(output_rows[0].keys()),
    )
    write_csv(
        PROCESSED / "industry_rate_calculation.csv",
        industry_calculation,
        [
            "industry_component",
            "rate_percent",
            "loan_balance_BDT_crore",
            "balance_weight",
            "balance_weight_percent",
        ],
    )

    return {
        "group_count": float(len(output_rows)),
        "loan_share_total_pct": share_total,
        "reconstructed_classified_ratio_pct": reconstructed_risk,
        "published_classified_ratio_pct": published_risk,
        "reconstructed_weighted_lending_rate_pct": reconstructed_rate,
        "published_all_loans_rate_pct": all_loans_rate,
        "industry_component_share_pct": industry_component_share,
        "historical_snapshot_count": float(len(history_by_snapshot)),
        "industry_rate_pct": float(
            next(row["loan_rate_percent"] for row in output_rows if row["model_group"] == "Industry")
        ),
    }


if __name__ == "__main__":
    summary = build_inputs()
    for name, value in summary.items():
        print(f"{name}: {value:.6f}")
