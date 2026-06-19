"""
metrics.py
All deterministic calculations for the Loss Ratios - Allocation dataset.
Every function takes the validated DataFrame (from data_loader.load_dataset)
and returns a small, JSON-friendly dict or DataFrame. NO function here
should ever be replaced by an LLM "estimate" - this is the source of truth.

Organized by the 8 analytical dimensions from the training-questions doc:
  1. Portfolio Performance
  2. Capital & Allocation Analysis
  3. Vintage & Timeline Analysis
  4. Manager-Level Slicing
  5. Cross-Dimensional Analysis
  6. Cross-Manager Benchmarking
  7. Data Quality & Validation
  8. Loss Ratio Specific
"""

import pandas as pd
from schema import LOSS_THRESHOLD


def _loss_mask(df):
    return df["effective_multiple"] < LOSS_THRESHOLD


# ---------------------------------------------------------------- #
# 1. Portfolio Performance
# ---------------------------------------------------------------- #

def loss_positions(df):
    sub = df[_loss_mask(df)]
    return {
        "count": int(len(sub)),
        "total_exposed_loss": float(sub["exposed_total_invested"].sum()),
        "companies": sub["entity_name"].tolist(),
    }


def avg_multiple_by(df, by=("asset_class", "vehicle_type")):
    cols = [c for c in by if c in df.columns]
    return (
        df.groupby(cols)["effective_multiple"]
        .mean()
        .reset_index()
        .rename(columns={"effective_multiple": "avg_multiple"})
    )


def manager_extremes(df):
    avg = df.groupby("fund_manager")["effective_multiple"].mean().sort_values()
    return {
        "lowest": avg.head(3).round(2).to_dict(),
        "highest": avg.tail(3).round(2).to_dict(),
    }


def multiple_distribution(df, bins=(0, 0.5, 1.0, 2.0, float("inf"))):
    labels = ["<0.5x", "0.5x-1.0x", "1.0x-2.0x", ">2.0x"]
    cut = pd.cut(df["effective_multiple"], bins=bins, labels=labels)
    return cut.value_counts().to_dict()


# ---------------------------------------------------------------- #
# 2. Capital & Allocation Analysis
# ---------------------------------------------------------------- #

def total_exposed_invested_active(df):
    active = df[~df["is_realized"]]
    return float(active["exposed_total_invested"].sum())


def allocation_pct_by_manager(df):
    g = df.groupby("fund_manager").agg(
        partnership_total_invested=("partnership_total_invested", "sum"),
        exposed_total_invested=("exposed_total_invested", "sum"),
    )
    g["implied_allocation_pct"] = (
        g["exposed_total_invested"] / g["partnership_total_invested"]
    )
    return g.reset_index()


def largest_realized_gap(df, top_n=5):
    d = df.copy()
    d["gap"] = (
        d["partnership_realized_gain_loss"] - d["exposed_realized_gain_loss"]
    ).abs()
    return d.nlargest(top_n, "gap")[
        ["entity_name", "fund_manager", "partnership_realized_gain_loss",
         "exposed_realized_gain_loss", "gap"]
    ]


# ---------------------------------------------------------------- #
# 3. Vintage & Timeline Analysis
# ---------------------------------------------------------------- #

def avg_holding_period_days(df):
    realized = df[df["is_realized"]].copy()
    realized["holding_days"] = (
        realized["exit_date"] - realized["initial_investment_date"]
    ).dt.days
    return float(realized["holding_days"].mean())


def multiple_by_vintage(df):
    return (
        df.groupby("vintage_year")["effective_multiple"]
        .mean()
        .reset_index()
        .rename(columns={"effective_multiple": "avg_multiple"})
    )


def longest_held_unexited(df, top_n=5):
    open_pos = df[~df["is_realized"]].copy()
    open_pos["days_held"] = (
        pd.Timestamp.now() - open_pos["initial_investment_date"]
    ).dt.days
    return open_pos.nlargest(top_n, "days_held")[
        ["entity_name", "fund_manager", "initial_investment_date", "days_held"]
    ]


def capital_deployed_by_vintage(df):
    return (
        df.groupby("vintage_year")["exposed_total_invested"]
        .sum()
        .reset_index()
    )


def loss_concentration_by_vintage(df):
    d = df.copy()
    d["is_loss"] = _loss_mask(d)
    return d.groupby("vintage_year")["is_loss"].mean().reset_index().rename(
        columns={"is_loss": "loss_rate"}
    )


# ---------------------------------------------------------------- #
# 4. Manager-Level Slicing
# ---------------------------------------------------------------- #

def manager_summary(df):
    d = df.copy()
    d["is_loss"] = _loss_mask(d)
    g = d.groupby("fund_manager").agg(
        exposed_total_invested=("exposed_total_invested", "sum"),
        exposed_return_of_capital=("exposed_return_of_capital", "sum"),
        exposed_realized_gain_loss=("exposed_realized_gain_loss", "sum"),
        n_companies=("entity_name", "nunique"),
        loss_ratio=("is_loss", "mean"),
        min_multiple=("effective_multiple", "min"),
        median_multiple=("effective_multiple", "median"),
        max_multiple=("effective_multiple", "max"),
        unrealized_exposed_capital=("exposed_total_invested",
                                     lambda s: s[~d.loc[s.index, "is_realized"]].sum()),
    ).reset_index()
    return g


# ---------------------------------------------------------------- #
# 5. Cross-Dimensional Analysis
# ---------------------------------------------------------------- #

def multiple_heatmap(df, row="asset_class", col="vintage_year"):
    return df.pivot_table(
        index=row, columns=col, values="effective_multiple", aggfunc="mean"
    )


def loss_ratio_by(df, by):
    d = df.copy()
    d["is_loss"] = _loss_mask(d)
    return d.groupby(list(by))["is_loss"].mean().reset_index().rename(
        columns={"is_loss": "loss_ratio"}
    )


def asset_class_consistency(df):
    """Standard deviation of multiple per asset class - lower = more consistent."""
    return (
        df.groupby("asset_class")["effective_multiple"]
        .std()
        .reset_index()
        .rename(columns={"effective_multiple": "multiple_std"})
        .sort_values("multiple_std")
    )


# ---------------------------------------------------------------- #
# 6. Cross-Manager Benchmarking
# ---------------------------------------------------------------- #

def manager_vs_portfolio_avg(df):
    portfolio_avg = df["effective_multiple"].mean()
    by_manager = df.groupby("fund_manager")["effective_multiple"].mean()
    out = by_manager.reset_index().rename(columns={"effective_multiple": "manager_avg"})
    out["portfolio_avg"] = portfolio_avg
    out["delta_vs_portfolio"] = out["manager_avg"] - portfolio_avg
    return out.sort_values("delta_vs_portfolio", ascending=False)


def capital_efficiency_by_manager(df):
    g = df.groupby("fund_manager").agg(
        exposed_realized_gain_loss=("exposed_realized_gain_loss", "sum"),
        exposed_total_invested=("exposed_total_invested", "sum"),
    )
    g["capital_efficiency"] = g["exposed_realized_gain_loss"] / g["exposed_total_invested"]
    return g.reset_index().sort_values("capital_efficiency", ascending=False)


# ---------------------------------------------------------------- #
# 7. Data Quality & Validation
# ---------------------------------------------------------------- #

def multiple_check_failures(df):
    if "multiple_check" not in df.columns:
        return pd.DataFrame()
    bad = df[df["multiple_check"].fillna(0) != 0]
    return bad[["entity_name", "fund_manager", "investment_multiple",
                "calculated_multiple_partnership", "multiple_check"]]


def exit_realized_mismatch(df):
    has_exit_no_gain = df[df["exit_date"].notna() & df["partnership_realized_gain_loss"].isna()]
    has_gain_no_exit = df[df["exit_date"].isna() & df["partnership_realized_gain_loss"].notna()]
    return {
        "exit_no_gain_loss": has_exit_no_gain["entity_name"].tolist(),
        "gain_loss_no_exit": has_gain_no_exit["entity_name"].tolist(),
    }


def duplicate_guids(df):
    if "entity_guid" not in df.columns:
        return []
    dupes = df["entity_guid"][df["entity_guid"].duplicated(keep=False)]
    return sorted(dupes.dropna().unique().tolist())


# ---------------------------------------------------------------- #
# 8. Loss Ratio Specific
# ---------------------------------------------------------------- #

def overall_loss_ratio(df):
    mask = _loss_mask(df)
    return {
        "loss_count": int(mask.sum()),
        "total_count": int(len(df)),
        "loss_ratio": float(mask.mean()),
    }


def pct_capital_in_loss(df):
    mask = _loss_mask(df)
    loss_capital = df.loc[mask, "exposed_total_invested"].sum()
    total_capital = df["exposed_total_invested"].sum()
    return float(loss_capital / total_capital) if total_capital else 0.0


def highest_loss_concentration(df, by="asset_class"):
    d = df.copy()
    d["is_loss"] = _loss_mask(d)
    rates = d.groupby(by)["is_loss"].mean().sort_values(ascending=False)
    return rates.reset_index().rename(columns={"is_loss": "loss_rate"})


# ---------------------------------------------------------------- #
# Per-entity "deal brief" used for narrative generation (per-deal commentary)
# ---------------------------------------------------------------- #

def deal_brief(df, entity_name):
    """Compact structured summary for ONE portfolio company - this is what
    gets passed to the LLM for narrative commentary, never raw rows."""
    rows = df[df["entity_name"] == entity_name]
    if rows.empty:
        return None
    r = rows.iloc[0]  # assume one row per entity; adjust if multiple periods exist
    portfolio_avg = df["effective_multiple"].mean()
    return {
        "entity_name": entity_name,
        "fund_manager": r.get("fund_manager"),
        "asset_class": r.get("asset_class"),
        "vehicle_type": r.get("vehicle_type"),
        "vintage_year": int(r["vintage_year"]) if pd.notna(r.get("vintage_year")) else None,
        "is_realized": bool(r.get("is_realized")),
        "jpm_multiple": float(r.get("jpm_multiple")) if pd.notna(r.get("jpm_multiple")) else None,
        "investment_multiple": float(r.get("investment_multiple")) if pd.notna(r.get("investment_multiple")) else None,
        "exposed_total_invested": float(r.get("exposed_total_invested", 0) or 0),
        "exposed_return_of_capital": float(r.get("exposed_return_of_capital", 0) or 0),
        "exposed_realized_gain_loss": float(r.get("exposed_realized_gain_loss", 0) or 0),
        "is_loss": bool(r.get("effective_multiple", 0) < LOSS_THRESHOLD) if pd.notna(r.get("effective_multiple")) else None,
        "multiple_check_flagged": bool(r.get("multiple_check", 0) != 0) if pd.notna(r.get("multiple_check")) else False,
        "portfolio_avg_multiple": float(portfolio_avg),
        "delta_vs_portfolio_avg": float(r.get("effective_multiple", 0) - portfolio_avg) if pd.notna(r.get("effective_multiple")) else None,
    }
