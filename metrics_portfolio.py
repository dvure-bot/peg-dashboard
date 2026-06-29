"""
metrics_portfolio.py
Deterministic calculations for the fund-of-funds portfolio summary/trend
question. Each function below maps to ONE bullet point from the user's
question - this is deliberate. A question this size must never be answered
in a single LLM call from raw data; it must be decomposed into sections,
each backed by its own computed numbers, each narrated separately, then
assembled. See report_writer.assemble_full_report() for the assembly step.

All functions expect the cleaned DataFrame from data_loader.load_dataset(),
extended with the fund-of-funds columns (nav, commitment_amount,
dry_powder, strategy, geography, sector, entry_type, relationship_status,
period).
"""

import pandas as pd


def _latest_period(df):
    return df["period"].max()


def _prior_period(df, periods_back=1):
    periods = sorted(df["period"].dropna().unique())
    if len(periods) <= periods_back:
        return None
    return periods[-1 - periods_back]


# ---------------- Current book snapshot (latest quarter) ---------------- #

def book_snapshot(df):
    latest = df[df["period"] == _latest_period(df)]
    return {
        "period": str(_latest_period(df)),
        "total_exposure": float(latest["exposed_total_invested"].sum()),
        "total_nav": float(latest["nav"].sum()),
        "total_dry_powder": float(latest["dry_powder"].sum()),
        "n_managers": int(latest["fund_manager"].nunique()),
        "n_funds": int(latest["investment_name"].nunique()),
        "n_portfolios": int(latest["portfolio_name"].nunique()) if "portfolio_name" in latest else None,
        "n_companies": int(latest["entity_name"].nunique()),
    }


def strategy_breakdown(df):
    latest = df[df["period"] == _latest_period(df)]
    g = latest.groupby("strategy").agg(
        nav=("nav", "sum"),
        dry_powder=("dry_powder", "sum"),
        exposure=("exposed_total_invested", "sum"),
    ).reset_index()
    g["pct_of_book"] = g["nav"] / g["nav"].sum()
    return g


def manager_concentration(df, top_n=10):
    latest = df[df["period"] == _latest_period(df)]
    g = latest.groupby("fund_manager").agg(
        exposure=("exposed_total_invested", "sum"),
        dry_powder=("dry_powder", "sum"),
        n_portfolios=("portfolio_name", "nunique") if "portfolio_name" in latest else ("entity_name", "nunique"),
    ).sort_values("exposure", ascending=False).reset_index()
    g["cumulative_pct"] = g["exposure"].cumsum() / g["exposure"].sum()
    top = g.head(top_n)
    n_for_80pct = int((g["cumulative_pct"] <= 0.80).sum()) + 1
    return {"top_managers": top, "managers_for_80pct_exposure": n_for_80pct}


def vintage_exposure(df):
    latest = df[df["period"] == _latest_period(df)]
    return latest.groupby("vintage_year").agg(
        exposure=("exposed_total_invested", "sum"),
        dry_powder=("dry_powder", "sum"),
    ).reset_index()


def relationship_and_entry_mix(df):
    latest = df[df["period"] == _latest_period(df)]
    rel = latest.groupby("relationship_status")["exposed_total_invested"].sum()
    entry = latest.groupby("entry_type")["exposed_total_invested"].sum()
    return {
        "by_relationship_status": rel.to_dict(),
        "by_entry_type": entry.to_dict(),
    }


def geography_sector_exposure(df):
    latest = df[df["period"] == _latest_period(df)]
    return {
        "by_geography": latest.groupby("geography")["exposed_total_invested"].sum().to_dict(),
        "by_sector": latest.groupby("sector")["exposed_total_invested"].sum().to_dict(),
    }


def exit_performance_by_strategy(df):
    latest = df[df["period"] == _latest_period(df)]
    exited = latest[latest["is_realized"]]
    g = exited.groupby("strategy").agg(
        n_exits=("entity_name", "count"),
        avg_multiple=("effective_multiple", "mean"),
        loss_rate=("effective_multiple", lambda s: (s < 1.0).mean()),
        profitable_share=("effective_multiple", lambda s: (s >= 1.0).mean()),
    ).reset_index()
    return g


# ---------------- Trend analysis (QoQ / YoY / multi-year) ---------------- #

def qoq_nav_bridge(df):
    """NAV bridge: starting NAV + new deployment + markups/markdowns - distributions = ending NAV.
    Requires per-period rows for the same entity to compute deltas."""
    latest_p, prior_p = _latest_period(df), _prior_period(df)
    if prior_p is None:
        return {"error": "No prior period available for QoQ comparison."}
    latest = df[df["period"] == latest_p].set_index("entity_name")
    prior = df[df["period"] == prior_p].set_index("entity_name")

    common = latest.index.intersection(prior.index)
    new_entities = latest.index.difference(prior.index)
    dropped_entities = prior.index.difference(latest.index)

    mark_change = (latest.loc[common, "nav"] - prior.loc[common, "nav"]).sum()
    new_deployment = latest.loc[new_entities, "exposed_total_invested"].sum()
    distributions = prior.loc[dropped_entities, "nav"].sum()  # exited positions' prior NAV

    return {
        "starting_nav": float(prior["nav"].sum()),
        "ending_nav": float(latest["nav"].sum()),
        "mark_change_existing_positions": float(mark_change),
        "new_deployment": float(new_deployment),
        "distributions_from_exits": float(distributions),
        "top_contributors": (
            (latest.loc[common, "nav"] - prior.loc[common, "nav"])
            .sort_values(ascending=False).head(5).to_dict()
        ),
        "top_detractors": (
            (latest.loc[common, "nav"] - prior.loc[common, "nav"])
            .sort_values().head(5).to_dict()
        ),
    }


def yoy_trend(df):
    periods = sorted(df["period"].dropna().unique())
    if len(periods) < 4:
        return {"error": "Fewer than 4 periods available - cannot compute a trailing-12-month comparison."}
    latest_p, year_ago_p = periods[-1], periods[-4]  # assumes quarterly periods
    latest = df[df["period"] == latest_p]
    year_ago = df[df["period"] == year_ago_p]
    return {
        "latest_period": str(latest_p),
        "year_ago_period": str(year_ago_p),
        "exit_loss_rate_latest": float((latest.loc[latest["is_realized"], "effective_multiple"] < 1.0).mean()),
        "exit_loss_rate_year_ago": float((year_ago.loc[year_ago["is_realized"], "effective_multiple"] < 1.0).mean()),
        "new_deployment_latest": float(latest["exposed_total_invested"].sum()),
        "new_deployment_year_ago": float(year_ago["exposed_total_invested"].sum()),
    }


def multi_year_direction(df, metric="nav", by=None):
    """Returns the metric over every period available, optionally grouped
    (e.g. by='strategy'), so the LLM narrates direction/momentum from
    real period-over-period numbers rather than guessing a trend."""
    cols = ["period"] + ([by] if by else [])
    return df.groupby(cols)[metric].sum().reset_index().sort_values("period")


def vintage_life_stage_comparison(df, metric="effective_multiple"):
    """Compares each vintage's performance at the SAME number of quarters
    since inception, so a 2-year-old vintage isn't unfairly compared to a
    10-year-old one at face value."""
    d = df.copy()
    d["quarters_since_inception"] = (
        (d["period"] - d["initial_investment_date"]).dt.days // 90
    )
    return d.groupby(["vintage_year", "quarters_since_inception"])[metric].mean().reset_index()


# ---------------- Manager history (growth, marks, exit track record, concentration) ---------------- #

def manager_history(df):
    """Per manager, per period: exposure, dry powder, avg multiple, loss
    rate, and share of total book. This is the raw time series everything
    else in this section is built from - always inspect/cite this rather
    than letting the LLM eyeball a single number and guess a trend."""
    d = df.copy()
    d["is_loss"] = d["effective_multiple"] < 1.0
    g = d.groupby(["fund_manager", "period"]).agg(
        exposure=("exposed_total_invested", "sum"),
        dry_powder=("dry_powder", "sum"),
        avg_multiple=("effective_multiple", "mean"),
        loss_rate=("is_loss", "mean"),
        n_exits=("is_realized", "sum"),
    ).reset_index()
    period_totals = g.groupby("period")["exposure"].sum().rename("period_total_exposure")
    g = g.merge(period_totals, on="period")
    g["share_of_book"] = g["exposure"] / g["period_total_exposure"]
    return g.sort_values(["fund_manager", "period"])


def _trend_direction(series):
    """Simple, auditable trend label from a numeric series ordered by time:
    compares the first half average to the second half average rather than
    fitting anything fancy - keeps it explainable in the narrative."""
    s = series.dropna()
    if len(s) < 2:
        return "insufficient_data"
    mid = len(s) // 2
    first_half, second_half = s.iloc[:mid].mean(), s.iloc[mid:].mean()
    if first_half == 0:
        return "insufficient_data"
    pct_change = (second_half - first_half) / abs(first_half)
    if pct_change > 0.05:
        return "increasing"
    elif pct_change < -0.05:
        return "decreasing"
    return "flat"


def manager_growth_and_track_record_trend(df):
    """For each manager: is exposure growing/shrinking, are marks (avg
    multiple) moving, is the exit loss rate improving/deteriorating versus
    that SAME manager's own history (not the portfolio average), and is
    their share of book creeping up (concentration)."""
    hist = manager_history(df)
    rows = []
    for manager, g in hist.groupby("fund_manager"):
        g = g.sort_values("period")
        rows.append({
            "fund_manager": manager,
            "exposure_trend": _trend_direction(g["exposure"]),
            "avg_multiple_trend": _trend_direction(g["avg_multiple"]),
            "loss_rate_trend": _trend_direction(g["loss_rate"]),
            "share_of_book_trend": _trend_direction(g["share_of_book"]),
            "latest_exposure": float(g["exposure"].iloc[-1]),
            "latest_share_of_book": float(g["share_of_book"].iloc[-1]),
            "latest_loss_rate": float(g["loss_rate"].iloc[-1]),
        })
    return pd.DataFrame(rows).sort_values("latest_exposure", ascending=False)


def concentration_creep(df):
    """Whether the top managers' combined share of the book is rising or
    falling over time - the portfolio-level concentration trend, distinct
    from any single manager's trend above."""
    hist = manager_history(df)
    top5_share_by_period = (
        hist.sort_values(["period", "exposure"], ascending=[True, False])
        .groupby("period")
        .apply(lambda g: g.head(5)["share_of_book"].sum())
        .reset_index(name="top5_share_of_book")
    )
    return top5_share_by_period


# ---------------- Vintage trends (value drivers, deployment pacing) ---------------- #

def vintage_value_trend(df):
    """Which vintages are driving value up/down over time, and how
    deployment is pacing per vintage across periods."""
    d = df.copy()
    g = d.groupby(["vintage_year", "period"]).agg(
        nav=("nav", "sum"),
        cumulative_deployed=("exposed_total_invested", "sum"),
        avg_multiple=("effective_multiple", "mean"),
    ).reset_index().sort_values(["vintage_year", "period"])

    rows = []
    for vintage, g2 in g.groupby("vintage_year"):
        rows.append({
            "vintage_year": vintage,
            "nav_trend": _trend_direction(g2["nav"]),
            "multiple_trend": _trend_direction(g2["avg_multiple"]),
            "latest_nav": float(g2["nav"].iloc[-1]),
            "latest_avg_multiple": float(g2["avg_multiple"].iloc[-1]),
        })
    return pd.DataFrame(rows).sort_values("latest_nav", ascending=False)


# ---------------- Strategy/asset-class mix shift over time ---------------- #

def strategy_mix_shift(df):
    """How the strategy mix (% of book) has shifted period to period, and
    how each strategy's avg multiple is trending - lets the LLM say
    'buyout has gone from 40% to 48% of the book over the last N quarters'
    instead of guessing."""
    d = df.copy()
    g = d.groupby(["period", "strategy"]).agg(
        nav=("nav", "sum"),
        avg_multiple=("effective_multiple", "mean"),
        new_deployment=("exposed_total_invested", "sum"),
    ).reset_index()
    period_totals = g.groupby("period")["nav"].sum().rename("period_total_nav")
    g = g.merge(period_totals, on="period")
    g["pct_of_book"] = g["nav"] / g["period_total_nav"]
    return g.sort_values(["strategy", "period"])


def strategy_performance_comparison(df):
    """Relative performance across strategies at the latest period, plus
    where future deployment (dry powder) is weighted - directly answers
    'how are strategies performing relative to each other'."""
    latest = df[df["period"] == _latest_period(df)]
    d = latest.copy()
    d["is_loss"] = d["effective_multiple"] < 1.0
    g = d.groupby("strategy").agg(
        avg_multiple=("effective_multiple", "mean"),
        loss_rate=("is_loss", "mean"),
        dry_powder=("dry_powder", "sum"),
    ).reset_index()
    g["dry_powder_share_of_future_deployment"] = g["dry_powder"] / g["dry_powder"].sum()
    return g.sort_values("avg_multiple", ascending=False)
