from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from scipy.optimize import linprog


def load_inputs(path: Path) -> tuple[list[dict[str, Any]], float]:
    """Load the cleaned eight-group data, retaining percentage-point units."""
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))

    if not rows:
        raise ValueError(f"No model input rows found in {path}")

    groups: list[dict[str, Any]] = []
    deposit_rates: set[float] = set()
    for row in rows:
        group = row["model_group"].strip()
        if not group:
            continue
        groups.append(
            {
                "model_group": group,
                "loan_share_pct": float(row["loan_share_percent"]),
                "risk_pct": float(row["classified_loan_ratio_percent"]),
                "loan_rate_pct": float(row["loan_rate_percent"]),
            }
        )
        deposit_rates.add(float(row["all_banks_deposit_rate_percent"]))

    if len(groups) != 8:
        raise ValueError(f"Expected 8 model groups, found {len(groups)}")
    if len({item["model_group"] for item in groups}) != len(groups):
        raise ValueError("Model input contains duplicate group names")
    if len(deposit_rates) != 1:
        raise ValueError("Expected one common All Banks deposit-rate value")

    share_total = sum(item["loan_share_pct"] for item in groups)
    if abs(share_total - 100.0) > 0.11:
        raise ValueError(f"Observed loan shares sum to {share_total:.4f}%, not 100%")

    return groups, deposit_rates.pop()


def portfolio_metrics(
    groups: list[dict[str, Any]],
    weights: list[float],
    deposit_rate_pct: float,
    risk_multiplier: float = 1.0,
    industry_rate_override_pct: float | None = None,
    objective_method: str = "full_rate",
) -> dict[str, float]:
    """Return metrics for weights expressed as fractions that sum to one."""
    rates = []
    for group in groups:
        rate = group["loan_rate_pct"]
        if group["model_group"] == "Industry" and industry_rate_override_pct is not None:
            rate = industry_rate_override_pct
        rates.append(rate)

    if objective_method not in {"full_rate", "classified_ratio_zero_yield"}:
        raise ValueError(f"Unsupported objective method {objective_method!r}")

    base_risk = sum(w * g["risk_pct"] for w, g in zip(weights, groups))
    stressed_risk = base_risk * risk_multiplier
    lending_rate = sum(w * rate for w, rate in zip(weights, rates))
    effective_rates = [
        rate
        if objective_method == "full_rate"
        else rate * (1.0 - group["risk_pct"] / 100.0)
        for rate, group in zip(rates, groups)
    ]
    effective_yield = sum(w * rate for w, rate in zip(weights, effective_rates))
    spread = effective_yield - deposit_rate_pct

    return {
        "weighted_lending_rate_pct": lending_rate,
        "effective_lending_yield_pct": effective_yield,
        "spread_proxy_pp": spread,
        "base_classified_ratio_pct": base_risk,
        "stressed_classified_ratio_pct": stressed_risk,
    }


def solve_portfolio(
    groups: list[dict[str, Any]],
    deposit_rate_pct: float,
    risk_limit_pct: float,
    sector_cap_pct: float,
    minimum_share_pct: float = 0.0,
    risk_multiplier: float = 1.0,
    industry_rate_override_pct: float | None = None,
    objective_method: str = "full_rate",
    observed_share_cap_multiple: float | None = None,
) -> dict[str, Any]:
    """Maximize the selected yield proxy subject to risk and exposure limits."""
    if not 0 < sector_cap_pct <= 100:
        raise ValueError("sector_cap_pct must be in (0, 100]")
    if not 0 <= minimum_share_pct <= sector_cap_pct:
        raise ValueError("minimum_share_pct must be between zero and sector_cap_pct")
    if minimum_share_pct * len(groups) > 100.0:
        raise ValueError("minimum-share floors leave no feasible portfolio")
    if risk_limit_pct <= 0:
        raise ValueError("risk_limit_pct must be positive")
    if risk_multiplier <= 0:
        raise ValueError("risk_multiplier must be positive")
    if objective_method not in {"full_rate", "classified_ratio_zero_yield"}:
        raise ValueError(f"Unsupported objective method {objective_method!r}")
    if observed_share_cap_multiple is not None and observed_share_cap_multiple <= 0:
        raise ValueError("observed_share_cap_multiple must be positive")

    rates = []
    for group in groups:
        rate = group["loan_rate_pct"]
        if group["model_group"] == "Industry" and industry_rate_override_pct is not None:
            rate = industry_rate_override_pct
        rates.append(rate)

    # scipy.linprog minimizes, so negate the spread objective. With sum(w)=1,
    # subtracting the common deposit rate changes the reported spread, not the
    # maximizing allocation.
    objective_rates = [
        rate
        if objective_method == "full_rate"
        else rate * (1.0 - group["risk_pct"] / 100.0)
        for rate, group in zip(rates, groups)
    ]
    objective = [-(rate - deposit_rate_pct) for rate in objective_rates]
    risk_coefficients = [group["risk_pct"] * risk_multiplier for group in groups]
    lower_bound = minimum_share_pct / 100.0
    group_caps_pct = [
        min(
            sector_cap_pct,
            group["loan_share_pct"] * observed_share_cap_multiple
            if observed_share_cap_multiple is not None
            else sector_cap_pct,
        )
        for group in groups
    ]
    bounds = [
        (lower_bound, cap_pct / 100.0)
        for cap_pct in group_caps_pct
    ]

    result = linprog(
        c=objective,
        A_ub=[risk_coefficients],
        b_ub=[risk_limit_pct],
        A_eq=[[1.0] * len(groups)],
        b_eq=[1.0],
        bounds=bounds,
        method="highs",
    )

    if not result.success:
        raise RuntimeError(
            "Linear program failed: "
            f"status={result.status}, message={result.message}, "
            f"risk_limit={risk_limit_pct}%, sector_cap={sector_cap_pct}%"
        )

    weights = [
        0.0 if abs(float(value)) < 1e-10 else float(value)
        for value in result.x
    ]
    metrics = portfolio_metrics(
        groups,
        weights,
        deposit_rate_pct,
        risk_multiplier=risk_multiplier,
        industry_rate_override_pct=industry_rate_override_pct,
        objective_method=objective_method,
    )
    risk_shadow_price = -float(result.ineqlin.marginals[0])
    sector_cap_shadow_price = (
        None
        if observed_share_cap_multiple is not None
        else -0.01 * sum(float(marginal) for marginal in result.upper.marginals)
    )
    return {
        "weights": weights,
        "metrics": metrics,
        "solver_status": result.message,
        "solver_iterations": int(result.nit),
        "risk_limit_pct": risk_limit_pct,
        "sector_cap_pct": sector_cap_pct,
        "minimum_share_pct": minimum_share_pct,
        "risk_multiplier": risk_multiplier,
        "objective_method": objective_method,
        "observed_share_cap_multiple": observed_share_cap_multiple,
        "group_caps_pct": group_caps_pct,
        "risk_shadow_price_pp_per_pp": risk_shadow_price,
        "sector_cap_shadow_price_pp_per_pp": sector_cap_shadow_price,
    }
