"""
query_router.py
Maps a free-text question to one of the 8 analytical dimensions and the
matching function(s) in metrics.py. Keyword-based routing - deliberately
simple and auditable rather than an LLM "guessing" which aggregation to run.

If you want LLM-assisted routing for messier questions, use route_with_llm()
which asks the model to pick ONE label from the fixed list below (never to
invent its own aggregation logic).
"""

import metrics as m

# (keywords, dimension_label, function_name, kwargs)
ROUTES = [
    (["below 1.0x", "loss position", "losses across"], "Portfolio Performance", m.loss_positions, {}),
    (["average", "multiple", "asset class", "vehicle type"], "Portfolio Performance", m.avg_multiple_by, {}),
    (["highest", "lowest", "fund managers"], "Portfolio Performance", m.manager_extremes, {}),
    (["distribution of investment multiples"], "Portfolio Performance", m.multiple_distribution, {}),

    (["total exposed total invested", "active", "unrealized"], "Capital & Allocation", m.total_exposed_invested_active, {}),
    (["implied allocation", "partnership total invested"], "Capital & Allocation", m.allocation_pct_by_manager, {}),
    (["largest gap", "realized gain/loss"], "Capital & Allocation", m.largest_realized_gap, {}),

    (["holding period"], "Vintage & Timeline", m.avg_holding_period_days, {}),
    (["vintage year", "multiple vary"], "Vintage & Timeline", m.multiple_by_vintage, {}),
    (["held the longest", "without an exit"], "Vintage & Timeline", m.longest_held_unexited, {}),
    (["capital deployed per vintage"], "Vintage & Timeline", m.capital_deployed_by_vintage, {}),
    (["concentration of loss positions", "vintage"], "Vintage & Timeline", m.loss_concentration_by_vintage, {}),

    (["for each fund manager", "manager summary", "manager level"], "Manager-Level", m.manager_summary, {}),

    (["heatmap", "asset class x vintage", "cross-dimensional"], "Cross-Dimensional", m.multiple_heatmap, {}),
    (["loss ratio by"], "Cross-Dimensional", m.loss_ratio_by, {"by": ["fund_manager", "vehicle_type"]}),
    (["most consistent performance", "standard deviation"], "Cross-Dimensional", m.asset_class_consistency, {}),

    (["compare to the overall portfolio average", "above/below median"], "Cross-Manager Benchmarking", m.manager_vs_portfolio_avg, {}),
    (["capital efficiency"], "Cross-Manager Benchmarking", m.capital_efficiency_by_manager, {}),

    (["multiple check", "discrepanc"], "Data Quality", m.multiple_check_failures, {}),
    (["exit date but no realized", "no exit"], "Data Quality", m.exit_realized_mismatch, {}),
    (["duplicate guid"], "Data Quality", m.duplicate_guids, {}),

    (["overall loss ratio"], "Loss Ratio Specific", m.overall_loss_ratio, {}),
    (["percentage of exposed total invested", "attributable to loss"], "Loss Ratio Specific", m.pct_capital_in_loss, {}),
    (["highest concentration of loss positions", "which asset class"], "Loss Ratio Specific", m.highest_loss_concentration, {}),
]


def route(question: str):
    """Return (dimension_label, function, kwargs) best matching the question,
    or (None, None, None) if nothing matches."""
    q = question.lower()
    for keywords, label, func, kwargs in ROUTES:
        if any(kw in q for kw in keywords):
            return label, func, kwargs
    return None, None, None


def route_with_llm(question: str, call_llm):
    """
    Optional fallback: ask the LLM to classify the question into exactly one
    of the fixed dimension labels below (it does NOT get to invent new
    aggregation logic). call_llm is any callable(prompt:str) -> str that
    hits your model endpoint.
    """
    labels = sorted({label for _, label, _, _ in ROUTES})
    prompt = (
        "Classify this question into exactly one of these categories, "
        "respond with the category name only:\n"
        f"{labels}\n\nQuestion: {question}"
    )
    label = call_llm(prompt).strip()
    matches = [r for r in ROUTES if r[1] == label]
    if not matches:
        return None, None, None
    _, label, func, kwargs = matches[0]
    return label, func, kwargs
