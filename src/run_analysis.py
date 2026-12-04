from __future__ import annotations

import csv
import html
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from optimize import load_inputs, portfolio_metrics, solve_portfolio  # noqa: E402


INPUT_PATH = ROOT / "data" / "processed" / "model_inputs_june_2026.csv"
RATE_TABLE_PATH = ROOT / "data" / "processed" / "table313_rates_june_2026.csv"
HISTORY_PATH = ROOT / "data" / "processed" / "table5_risk_history.csv"
MAPPING_PATH = ROOT / "sector_mapping.csv"
ASSUMPTIONS_PATH = ROOT / "assumptions.csv"
OUTPUT_DIR = ROOT / "outputs"


def read_assumptions(path: Path) -> dict[str, dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    settings: dict[str, dict[str, str]] = {}
    for row in rows:
        settings.setdefault(row["scenario_id"], {})[row["parameter"]] = row["value"]
    return settings


def get_number(
    assumptions: dict[str, dict[str, str]], scenario: str, parameter: str
) -> float:
    try:
        return float(assumptions[scenario][parameter])
    except (KeyError, ValueError) as error:
        raise ValueError(
            f"Missing numeric assumption {scenario}.{parameter} in assumptions.csv"
        ) from error


def load_industry_rate_endpoints(path: Path) -> tuple[float, float]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    rates = {
        row["official_rate_category"]: float(row["all_banks_loan_rate_percent"])
        for row in rows
    }
    return (
        rates["Industry: Term loan"],
        rates["Industry: Working capital financing"],
    )


def load_historical_snapshots(
    history_path: Path,
    mapping_path: Path,
    current_groups: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    with history_path.open("r", newline="", encoding="utf-8-sig") as stream:
        history_rows = list(csv.DictReader(stream))
    with mapping_path.open("r", newline="", encoding="utf-8-sig") as stream:
        mapping_rows = list(csv.DictReader(stream))

    category_to_group = {
        row["banking_sector_update_table5_label"]: row["model_group"]
        for row in mapping_rows
    }
    current_by_group = {row["model_group"]: row for row in current_groups}
    snapshots: dict[str, list[dict[str, Any]]] = {}
    totals: dict[str, dict[str, float]] = {}
    for row in history_rows:
        snapshot = row["snapshot"].strip()
        official_group = row["official_group"].strip()
        if official_group.lower() == "total":
            if snapshot in totals:
                raise ValueError(f"Duplicate Total row for snapshot {snapshot}")
            totals[snapshot] = {
                "share_pct": float(row["loan_share_percent"]),
                "risk_pct": float(row["classified_loan_ratio_percent"]),
            }
            continue
        if official_group not in category_to_group:
            raise ValueError(f"Unmapped historical Table 5 category {official_group!r}")
        model_group = category_to_group[official_group]
        if model_group not in current_by_group:
            raise ValueError(f"No current rate input for {model_group!r}")
        snapshots.setdefault(snapshot, []).append(
            {
                **current_by_group[model_group],
                "loan_share_pct": float(row["loan_share_percent"]),
                "risk_pct": float(row["classified_loan_ratio_percent"]),
            }
        )

    expected_snapshots = {"2025-06", "2026-03", "2026-06"}
    if set(snapshots) != expected_snapshots:
        raise ValueError(f"Unexpected Table 5 snapshots: {sorted(snapshots)}")
    for snapshot, snapshot_groups in snapshots.items():
        if len(snapshot_groups) != 8 or len({g["model_group"] for g in snapshot_groups}) != 8:
            raise ValueError(f"Snapshot {snapshot} must cover eight unique groups")
        if snapshot not in totals:
            raise ValueError(f"Snapshot {snapshot} is missing its published Total row")
        share_total = sum(g["loan_share_pct"] for g in snapshot_groups)
        risk_total = sum(g["loan_share_pct"] * g["risk_pct"] / 100 for g in snapshot_groups)
        if abs(share_total - totals[snapshot]["share_pct"]) > 0.11:
            raise ValueError(f"Snapshot {snapshot} shares do not match its Table 5 total")
        if abs(risk_total - totals[snapshot]["risk_pct"]) > 0.11:
            raise ValueError(f"Snapshot {snapshot} classified-loan ratio does not match its Table 5 total")
    return snapshots


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: float, digits: int = 6) -> str:
    return f"{value:.{digits}f}"


def make_scenario(
    scenario_id: str,
    scenario_type: str,
    groups: list[dict[str, Any]],
    deposit_rate_pct: float,
    risk_limit_pct: float,
    sector_cap_pct: float,
    minimum_share_pct: float = 0.0,
    risk_multiplier: float = 1.0,
    industry_rate_override_pct: float | None = None,
    objective_method: str = "full_rate",
    observed_share_cap_multiple: float | None = None,
    risk_snapshot: str = "2026-06",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    result = solve_portfolio(
        groups,
        deposit_rate_pct,
        risk_limit_pct,
        sector_cap_pct,
        minimum_share_pct=minimum_share_pct,
        risk_multiplier=risk_multiplier,
        industry_rate_override_pct=industry_rate_override_pct,
        objective_method=objective_method,
        observed_share_cap_multiple=observed_share_cap_multiple,
    )
    weights = result["weights"]
    metrics = result["metrics"]
    observed_weights = [g["loan_share_pct"] / 100.0 for g in groups]
    observed_metrics = portfolio_metrics(
        groups,
        observed_weights,
        deposit_rate_pct,
        risk_multiplier=risk_multiplier,
        industry_rate_override_pct=industry_rate_override_pct,
        objective_method=objective_method,
    )
    group_caps_pct = result["group_caps_pct"]
    baseline_cap_feasible = max(observed_weights) <= sector_cap_pct / 100.0 + 1e-9
    baseline_group_cap_feasible = all(
        weight * 100.0 <= cap + 1e-9
        for weight, cap in zip(observed_weights, group_caps_pct)
    )
    weight_sum = sum(weights)
    max_weight = max(weights)
    min_weight = min(weights)
    risk_compliant = metrics["stressed_classified_ratio_pct"] <= risk_limit_pct + 1e-7
    cap_compliant = max_weight <= sector_cap_pct / 100.0 + 1e-7
    group_cap_compliant = all(
        weight * 100.0 <= cap + 1e-7
        for weight, cap in zip(weights, group_caps_pct)
    )
    floor_compliant = min_weight >= minimum_share_pct / 100.0 - 1e-7
    weights_compliant = abs(weight_sum - 1.0) <= 1e-7 and min_weight >= -1e-7
    if not (risk_compliant and cap_compliant and group_cap_compliant and floor_compliant and weights_compliant):
        raise RuntimeError(f"Solver output failed constraint audit for {scenario_id}")

    summary = {
        "scenario_id": scenario_id,
        "scenario_type": scenario_type,
        "risk_snapshot": risk_snapshot,
        "objective_method": objective_method,
        "risk_limit_pct": fmt(risk_limit_pct, 3),
        "sector_cap_pct": fmt(sector_cap_pct, 3),
        "observed_share_cap_multiple": fmt(observed_share_cap_multiple, 3) if observed_share_cap_multiple is not None else "",
        "minimum_share_pct": fmt(minimum_share_pct, 3),
        "risk_multiplier": fmt(risk_multiplier, 3),
        "industry_rate_pct": fmt(
            industry_rate_override_pct
            if industry_rate_override_pct is not None
            else next(g["loan_rate_pct"] for g in groups if g["model_group"] == "Industry"),
            6,
        ),
        "weighted_lending_rate_pct": fmt(metrics["weighted_lending_rate_pct"], 6),
        "effective_lending_yield_pct": fmt(metrics["effective_lending_yield_pct"], 6),
        "spread_proxy_pp": fmt(metrics["spread_proxy_pp"], 6),
        "observed_mix_effective_yield_pct": fmt(observed_metrics["effective_lending_yield_pct"], 6),
        "observed_mix_spread_proxy_pp": fmt(observed_metrics["spread_proxy_pp"], 6),
        "stressed_classified_ratio_pct": fmt(metrics["stressed_classified_ratio_pct"], 6),
        "base_classified_ratio_pct": fmt(metrics["base_classified_ratio_pct"], 6),
        "risk_slack_pp": fmt(
            risk_limit_pct - metrics["stressed_classified_ratio_pct"], 6
        ),
        "weight_sum": fmt(weight_sum, 8),
        "maximum_optimized_share_pct": fmt(max_weight * 100.0, 6),
        "minimum_optimized_share_pct": fmt(min_weight * 100.0, 6),
        "risk_constraint_pass": str(risk_compliant).lower(),
        "concentration_constraint_pass": str(cap_compliant).lower(),
        "group_cap_constraints_pass": str(group_cap_compliant).lower(),
        "minimum_share_floor_pass": str(floor_compliant).lower(),
        "normalization_pass": str(weights_compliant).lower(),
        "observed_mix_risk_pct": fmt(observed_metrics["stressed_classified_ratio_pct"], 6),
        "observed_mix_meets_risk_limit": str(
            observed_metrics["stressed_classified_ratio_pct"] <= risk_limit_pct + 1e-9
        ).lower(),
        "observed_mix_meets_sector_cap": str(baseline_cap_feasible).lower(),
        "observed_mix_meets_group_caps": str(baseline_group_cap_feasible).lower(),
        "risk_shadow_price_pp_per_pp": fmt(result["risk_shadow_price_pp_per_pp"], 6),
        "sector_cap_shadow_price_pp_per_pp": fmt(result["sector_cap_shadow_price_pp_per_pp"], 6) if result["sector_cap_shadow_price_pp_per_pp"] is not None else "",
        "solver_status": result["solver_status"],
        "solver_iterations": result["solver_iterations"],
    }

    allocation_rows = []
    for group, weight, group_cap in zip(groups, weights, group_caps_pct):
        rate = group["loan_rate_pct"]
        if group["model_group"] == "Industry" and industry_rate_override_pct is not None:
            rate = industry_rate_override_pct
        effective_yield = (
            rate
            if objective_method == "full_rate"
            else rate * (1.0 - group["risk_pct"] / 100.0)
        )
        allocation_rows.append(
            {
                "scenario_id": scenario_id,
                "scenario_type": scenario_type,
                "risk_snapshot": risk_snapshot,
                "objective_method": objective_method,
                "model_group": group["model_group"],
                "optimized_weight_fraction": fmt(weight, 8),
                "optimized_share_pct": fmt(weight * 100.0, 6),
                "observed_share_pct": fmt(group["loan_share_pct"], 3),
                "classified_loan_ratio_pct": fmt(group["risk_pct"], 3),
                "loan_rate_pct": fmt(rate, 6),
                "effective_lending_yield_pct": fmt(effective_yield, 6),
                "maximum_allowed_share_pct": fmt(group_cap, 6),
                "spread_proxy_pp": fmt(effective_yield - deposit_rate_pct, 6),
            }
        )
    return summary, allocation_rows


def make_benchmark(
    name: str,
    groups: list[dict[str, Any]],
    weights: list[float],
    deposit_rate_pct: float,
    risk_limit_pct: float,
    sector_cap_pct: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    metrics = portfolio_metrics(groups, weights, deposit_rate_pct)
    cap_feasible = max(weights) <= sector_cap_pct / 100.0 + 1e-9
    risk_feasible = metrics["base_classified_ratio_pct"] <= risk_limit_pct + 1e-9
    summary = {
        "benchmark": name,
        "weighted_lending_rate_pct": fmt(metrics["weighted_lending_rate_pct"], 6),
        "spread_proxy_pp": fmt(metrics["spread_proxy_pp"], 6),
        "classified_ratio_proxy_pct": fmt(metrics["base_classified_ratio_pct"], 6),
        "meets_base_risk_limit": str(risk_feasible).lower(),
        "meets_base_sector_cap": str(cap_feasible).lower(),
    }
    detail = [
        {
            "benchmark": name,
            "model_group": group["model_group"],
            "share_pct": fmt(weight * 100.0, 6),
        }
        for group, weight in zip(groups, weights)
    ]
    return summary, detail


def svg_bar_chart(
    path: Path,
    groups: list[dict[str, Any]],
    observed: list[float],
    optimized: list[float],
    risk_limit_pct: float,
    sector_cap_pct: float,
) -> None:
    width, height = 1100, 690
    left, right, top, bottom = 310, 70, 90, 95
    chart_width = width - left - right
    row_height = 62
    max_value = max(50.0, max(observed + optimized) * 1.08)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#18212f}.title{font-size:25px;font-weight:700}.sub{font-size:15px;fill:#526174}.label{font-size:15px}.axis{font-size:13px;fill:#526174}.value{font-size:13px;font-weight:700}</style>',
        '<text x="55" y="42" class="title">Observed portfolio vs optimized base allocation</text>',
        f'<text x="55" y="68" class="sub">Base scenario: Q = {risk_limit_pct:.1f}% classified-loan proxy; maximum {sector_cap_pct:.0f}% in any one group</text>',
    ]
    for tick in range(0, int(max_value) + 1, 10):
        x = left + chart_width * tick / max_value
        parts.append(f'<line x1="{x:.1f}" y1="{top-8}" x2="{x:.1f}" y2="{height-bottom+4}" stroke="#dce3ec" stroke-width="1"/>')
        parts.append(f'<text x="{x:.1f}" y="{height-bottom+28}" text-anchor="middle" class="axis">{tick}%</text>')
    for i, group in enumerate(groups):
        y = top + i * row_height
        name = html.escape(group["model_group"])
        parts.append(f'<text x="{left-18}" y="{y+23}" text-anchor="end" class="label">{name}</text>')
        obs_width = chart_width * observed[i] / max_value
        opt_width = chart_width * optimized[i] / max_value
        parts.append(f'<rect x="{left}" y="{y+4}" width="{obs_width:.2f}" height="17" rx="3" fill="#8da0b6"/>')
        parts.append(f'<rect x="{left}" y="{y+27}" width="{opt_width:.2f}" height="17" rx="3" fill="#ed8b32"/>')
        parts.append(f'<text x="{left+obs_width+6:.1f}" y="{y+18}" class="value">{observed[i]:.1f}%</text>')
        parts.append(f'<text x="{left+opt_width+6:.1f}" y="{y+41}" class="value">{optimized[i]:.1f}%</text>')
    legend_y = height - 28
    parts.extend([
        f'<rect x="{left}" y="{legend_y-12}" width="16" height="16" fill="#8da0b6"/>',
        f'<text x="{left+24}" y="{legend_y}" class="axis">Observed June 2026 loan shares</text>',
        f'<rect x="{left+260}" y="{legend_y-12}" width="16" height="16" fill="#ed8b32"/>',
        f'<text x="{left+284}" y="{legend_y}" class="axis">Optimized base allocation</text>',
        '</svg>',
    ])
    path.write_text("\n".join(parts), encoding="utf-8")


def svg_frontier(
    path: Path,
    risk_rows: list[dict[str, Any]],
) -> None:
    width, height = 920, 560
    left, right, top, bottom = 95, 55, 82, 85
    plot_w, plot_h = width - left - right, height - top - bottom
    values = sorted(
        (float(r["risk_limit_pct"]), float(r["spread_proxy_pp"]))
        for r in risk_rows
    )
    x_min, x_max = min(x for x, _ in values), max(x for x, _ in values)
    y_min = min(v for _, v in values) - 0.12
    y_max = max(v for _, v in values) + 0.12

    def px(x: float) -> float:
        return left + (x - x_min) / (x_max - x_min) * plot_w

    def py(y: float) -> float:
        return top + (y_max - y) / (y_max - y_min) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#18212f}.title{font-size:24px;font-weight:700}.sub{font-size:14px;fill:#526174}.axis{font-size:13px;fill:#526174}.value{font-size:14px;font-weight:700;paint-order:stroke;stroke:#ffffff;stroke-width:5px;stroke-linejoin:round}</style>',
        '<text x="52" y="40" class="title">Risk ceiling and optimal spread proxy</text>',
        '<text x="52" y="64" class="sub">Full-rate objective; 50% maximum exposure per group</text>',
    ]
    x_ticks = [tick for tick in [20, 25, 30, 35, 40] if x_min <= tick <= x_max]
    if x_max not in x_ticks:
        x_ticks.append(x_max)
    for tick in x_ticks:
        x = px(float(tick))
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{height-bottom}" stroke="#e0e6ee"/>')
        parts.append(f'<text x="{x:.1f}" y="{height-bottom+27}" text-anchor="middle" class="axis">{tick:g}%</text>')
    for i in range(5):
        value = y_min + (y_max - y_min) * i / 4
        y = py(value)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e0e6ee"/>')
        parts.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" class="axis">{value:.2f}</text>')
    points = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in values)
    parts.append(f'<polyline points="{points}" fill="none" stroke="#2764ae" stroke-width="3"/>')
    labels = {
        20.0: "20%",
        30.0: "30%",
        33.3: "Base 33.3%",
        40.0: "40%",
    }
    for x, y in values:
        parts.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="#ed8b32" stroke="#ffffff" stroke-width="1"/>')
        label = labels.get(round(x, 1))
        if label:
            if round(x, 1) == x_min:
                parts.append(f'<text x="{px(x)+12:.1f}" y="{py(y)+24:.1f}" text-anchor="start" class="value">{label}: {y:.3f} pp</text>')
            else:
                parts.append(f'<text x="{px(x)-10:.1f}" y="{py(y)-18:.1f}" text-anchor="end" class="value">{label}: {y:.3f} pp</text>')
    parts.append(f'<text x="{left+plot_w/2:.1f}" y="{height-25}" text-anchor="middle" class="axis">Maximum weighted classified-loan ratio proxy (Q)</text>')
    parts.append(f'<text x="25" y="{top+plot_h/2:.1f}" text-anchor="middle" class="axis" transform="rotate(-90 25 {top+plot_h/2:.1f})">Optimal lending-rate spread proxy (percentage points)</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    groups, deposit_rate_pct = load_inputs(INPUT_PATH)
    historical_snapshots = load_historical_snapshots(HISTORY_PATH, MAPPING_PATH, groups)
    assumptions = read_assumptions(ASSUMPTIONS_PATH)
    base_risk_limit = get_number(assumptions, "base", "risk_limit_Q")
    base_sector_cap = get_number(assumptions, "base", "maximum_exposure_per_group")
    risk_tight = get_number(assumptions, "risk_tight_30", "risk_limit_Q")
    risk_relaxed = get_number(assumptions, "risk_relaxed_36", "risk_limit_Q")
    frontier_start = int(get_number(assumptions, "risk_frontier", "risk_limit_start"))
    frontier_end = int(get_number(assumptions, "risk_frontier", "risk_limit_end"))
    frontier_step = int(get_number(assumptions, "risk_frontier", "risk_limit_step"))
    if frontier_step <= 0 or frontier_end < frontier_start:
        raise ValueError("Invalid risk_frontier range in assumptions.csv")
    cap_tight = get_number(assumptions, "cap_tight_40", "maximum_exposure_per_group")
    cap_relaxed = get_number(assumptions, "cap_relaxed_60", "maximum_exposure_per_group")
    stress_levels = [
        ("risk_stress_1_00", get_number(assumptions, "risk_stress_1_00", "risk_multiplier")),
        ("risk_stress_1_10", get_number(assumptions, "risk_stress_1_10", "risk_multiplier")),
        ("risk_stress_1_20", get_number(assumptions, "risk_stress_1_20", "risk_multiplier")),
    ]
    term_rate, working_capital_rate = load_industry_rate_endpoints(RATE_TABLE_PATH)
    weighted_industry_rate = next(
        group["loan_rate_pct"] for group in groups if group["model_group"] == "Industry"
    )

    scenario_specs: list[dict[str, Any]] = []

    def add_spec(
        scenario_id: str,
        scenario_type: str,
        *,
        q: float = base_risk_limit,
        cap: float = base_sector_cap,
        floor: float = 0.0,
        multiplier: float = 1.0,
        industry_rate: float | None = None,
        objective_method: str = assumptions["base"]["objective_method"],
        observed_share_cap_multiple: float | None = None,
        scenario_groups: list[dict[str, Any]] = groups,
        risk_snapshot: str = "2026-06",
    ) -> None:
        scenario_specs.append(
            {
                "scenario_id": scenario_id,
                "scenario_type": scenario_type,
                "groups": scenario_groups,
                "q": q,
                "cap": cap,
                "floor": floor,
                "multiplier": multiplier,
                "industry_rate": industry_rate,
                "objective_method": objective_method,
                "observed_share_cap_multiple": observed_share_cap_multiple,
                "risk_snapshot": risk_snapshot,
            }
        )

    for q in range(frontier_start, frontier_end + 1, frontier_step):
        if q == int(risk_tight):
            scenario_id = "risk_tight_30"
        elif q == int(risk_relaxed):
            scenario_id = "risk_relaxed_36"
        else:
            scenario_id = f"risk_frontier_{q}"
        add_spec(scenario_id, "risk_limit", q=float(q))
    add_spec("risk_base_33_3", "risk_limit", q=base_risk_limit)

    for name, cap in [
        ("cap_tight_40", cap_tight),
        ("cap_base_50", base_sector_cap),
        ("cap_relaxed_60", cap_relaxed),
    ]:
        add_spec(name, "concentration", cap=cap)
    for name, multiplier in stress_levels:
        add_spec(name, "risk_stress", multiplier=multiplier)
    for name, industry_rate in [
        ("industry_rate_term_12_37", term_rate),
        ("industry_rate_weighted", weighted_industry_rate),
        ("industry_rate_working_capital_12_47", working_capital_rate),
    ]:
        add_spec(name, "industry_rate_sensitivity", industry_rate=industry_rate)

    for name, minimum_share in [
        ("diversification_floor_1", get_number(assumptions, "diversification_floor_1", "minimum_share_each_group")),
        ("diversification_floor_2", get_number(assumptions, "diversification_floor_2", "minimum_share_each_group")),
    ]:
        add_spec(name, "diversification_floor", floor=minimum_share)

    add_spec(
        "nonaccrual_zero_yield",
        "objective_sensitivity",
        objective_method=assumptions["nonaccrual_zero_yield"]["objective_method"],
    )
    add_spec(
        "realism_cap_2x_observed",
        "observed_share_cap",
        observed_share_cap_multiple=get_number(assumptions, "realism_cap_2x", "observed_share_cap_multiple"),
    )
    add_spec(
        "nonaccrual_zero_yield_realism_2x",
        "combined_sensitivity",
        objective_method=assumptions["nonaccrual_zero_yield_realism_2x"]["objective_method"],
        observed_share_cap_multiple=get_number(
            assumptions,
            "nonaccrual_zero_yield_realism_2x",
            "observed_share_cap_multiple",
        ),
    )
    for snapshot in ("2025-06", "2026-03", "2026-06"):
        add_spec(
            f"historical_snapshot_{snapshot}",
            "historical_snapshot",
            scenario_groups=historical_snapshots[snapshot],
            risk_snapshot=snapshot,
        )

    scenario_summaries: list[dict[str, Any]] = []
    allocation_rows: list[dict[str, Any]] = []
    for spec in scenario_specs:
        summary, allocations = make_scenario(
            spec["scenario_id"],
            spec["scenario_type"],
            spec["groups"],
            deposit_rate_pct,
            spec["q"],
            spec["cap"],
            minimum_share_pct=spec["floor"],
            risk_multiplier=spec["multiplier"],
            industry_rate_override_pct=spec["industry_rate"],
            objective_method=spec["objective_method"],
            observed_share_cap_multiple=spec["observed_share_cap_multiple"],
            risk_snapshot=spec["risk_snapshot"],
        )
        scenario_summaries.append(summary)
        allocation_rows.extend(allocations)

    observed_weights = [g["loan_share_pct"] / 100.0 for g in groups]
    equal_weights = [1.0 / len(groups)] * len(groups)
    benchmark_summaries: list[dict[str, Any]] = []
    benchmark_details: list[dict[str, Any]] = []
    for name, weights in [("observed_june_2026", observed_weights), ("equal_share", equal_weights)]:
        summary, details = make_benchmark(
            name,
            groups,
            weights,
            deposit_rate_pct,
            base_risk_limit,
            base_sector_cap,
        )
        benchmark_summaries.append(summary)
        benchmark_details.extend(details)

    write_csv(
        OUTPUT_DIR / "scenario_summary.csv",
        scenario_summaries,
        list(scenario_summaries[0].keys()),
    )
    write_csv(
        OUTPUT_DIR / "allocations_by_scenario.csv",
        allocation_rows,
        list(allocation_rows[0].keys()),
    )
    write_csv(
        OUTPUT_DIR / "benchmark_comparison.csv",
        benchmark_summaries,
        list(benchmark_summaries[0].keys()),
    )
    write_csv(
        OUTPUT_DIR / "benchmark_allocations.csv",
        benchmark_details,
        list(benchmark_details[0].keys()),
    )
    validation_rows = [
        {
            "scenario_id": row["scenario_id"],
            "solver_status": row["solver_status"],
            "weight_sum": row["weight_sum"],
            "maximum_optimized_share_pct": row["maximum_optimized_share_pct"],
            "minimum_optimized_share_pct": row["minimum_optimized_share_pct"],
            "risk_limit_pct": row["risk_limit_pct"],
            "stressed_classified_ratio_pct": row["stressed_classified_ratio_pct"],
            "risk_constraint_pass": row["risk_constraint_pass"],
            "concentration_constraint_pass": row["concentration_constraint_pass"],
            "group_cap_constraints_pass": row["group_cap_constraints_pass"],
            "minimum_share_floor_pass": row["minimum_share_floor_pass"],
            "normalization_pass": row["normalization_pass"],
        }
        for row in scenario_summaries
    ]
    write_csv(
        OUTPUT_DIR / "solution_validation.csv",
        validation_rows,
        list(validation_rows[0].keys()),
    )

    risk_rows = [row for row in scenario_summaries if row["scenario_type"] == "risk_limit"]
    cap_rows = [row for row in scenario_summaries if row["scenario_type"] == "concentration"]
    stress_rows = [row for row in scenario_summaries if row["scenario_type"] == "risk_stress"]
    industry_rows = [row for row in scenario_summaries if row["scenario_type"] == "industry_rate_sensitivity"]
    diversification_rows = [row for row in scenario_summaries if row["scenario_type"] == "diversification_floor"]
    objective_rows = [row for row in scenario_summaries if row["scenario_type"] == "objective_sensitivity"]
    observed_share_cap_rows = [row for row in scenario_summaries if row["scenario_type"] == "observed_share_cap"]
    historical_rows = [row for row in scenario_summaries if row["scenario_type"] == "historical_snapshot"]
    combined_rows = [row for row in scenario_summaries if row["scenario_type"] == "combined_sensitivity"]
    for filename, rows in [
        ("risk_limit_scenarios.csv", risk_rows),
        ("concentration_sensitivity.csv", cap_rows),
        ("risk_stress_scenarios.csv", stress_rows),
        ("industry_rate_sensitivity.csv", industry_rows),
        ("diversification_floor_sensitivity.csv", diversification_rows),
        ("objective_sensitivity.csv", objective_rows),
        ("observed_share_cap_sensitivity.csv", observed_share_cap_rows),
        ("historical_snapshot_sensitivity.csv", historical_rows),
        ("combined_sensitivity.csv", combined_rows),
    ]:
        write_csv(OUTPUT_DIR / filename, rows, list(rows[0].keys()))

    shadow_price_rows = [
        {
            "scenario_id": row["scenario_id"],
            "risk_limit_pct": row["risk_limit_pct"],
            "spread_proxy_pp": row["spread_proxy_pp"],
            "risk_shadow_price_pp_per_pp": row["risk_shadow_price_pp_per_pp"],
            "sector_cap_shadow_price_pp_per_pp": row["sector_cap_shadow_price_pp_per_pp"],
        }
        for row in risk_rows
    ]
    write_csv(
        OUTPUT_DIR / "risk_frontier_shadow_prices.csv",
        shadow_price_rows,
        list(shadow_price_rows[0].keys()),
    )

    base_summary = next(row for row in scenario_summaries if row["scenario_id"] == "risk_base_33_3")
    base_allocations = [
        row for row in allocation_rows if row["scenario_id"] == "risk_base_33_3"
    ]
    optimized = [float(row["optimized_share_pct"]) for row in base_allocations]
    observed = [g["loan_share_pct"] for g in groups]
    svg_bar_chart(
        OUTPUT_DIR / "base_allocation_comparison.svg",
        groups,
        observed,
        optimized,
        base_risk_limit,
        base_sector_cap,
    )
    svg_frontier(OUTPUT_DIR / "risk_ceiling_frontier.svg", risk_rows)

    print("Analysis complete")
    print(f"Base scenario risk ceiling: {base_risk_limit:.1f}%")
    print(f"Base scenario sector cap: {base_sector_cap:.1f}%")
    print(f"Base spread proxy: {base_summary['spread_proxy_pp']} percentage points")
    print(f"Base classified-loan ratio proxy: {base_summary['stressed_classified_ratio_pct']}%")
    print(f"Base risk shadow price: {base_summary['risk_shadow_price_pp_per_pp']} pp per 1 pp of risk ceiling")
    print(f"Base cap shadow price: {base_summary['sector_cap_shadow_price_pp_per_pp']} pp per 1 pp of cap")
    print(f"Scenario results: {len(scenario_summaries)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
