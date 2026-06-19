"""
data_loader.py
Loads the Loss Ratios - Allocation Excel/xlsm file into a clean,
validated pandas DataFrame with canonical column names.

Usage:
    from data_loader import load_dataset
    df = load_dataset("path/to/LLM Upload.xlsm")
"""

import pandas as pd
from schema import COLUMN_ALIASES, REQUIRED, DATE_COLUMNS, NUMERIC_COLUMNS


def _build_rename_map(actual_columns):
    """Map actual sheet headers -> canonical names using COLUMN_ALIASES."""
    lower_to_actual = {c.strip().lower(): c for c in actual_columns}
    rename_map = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            key = alias.strip().lower()
            if key in lower_to_actual:
                rename_map[lower_to_actual[key]] = canonical
                break
    return rename_map


def load_dataset(path: str, sheet_name=0) -> pd.DataFrame:
    """
    Load the dataset, validate required columns exist, coerce types.
    Raises ValueError with a clear message if required columns are missing.
    """
    raw = pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")

    rename_map = _build_rename_map(raw.columns)
    df = raw.rename(columns=rename_map)

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(
            f"Dataset is missing required columns: {missing}. "
            f"Found columns: {list(raw.columns)}"
        )

    for col in DATE_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Derive a single "effective multiple" used for loss classification:
    # prefer jpm_multiple, fall back to investment_multiple
    if "jpm_multiple" in df.columns:
        df["effective_multiple"] = df["jpm_multiple"]
    else:
        df["effective_multiple"] = pd.NA

    if "investment_multiple" in df.columns:
        df["effective_multiple"] = df["effective_multiple"].fillna(
            df["investment_multiple"]
        )

    df["vintage_year"] = df["initial_investment_date"].dt.year
    df["is_realized"] = df["exit_date"].notna()
    if "calculated_multiple_partnership" not in df.columns and {
        "partnership_return_of_capital", "partnership_realized_gain_loss",
        "partnership_total_invested",
    }.issubset(df.columns):
        df["calculated_multiple_partnership"] = (
            df["partnership_return_of_capital"] + df["partnership_realized_gain_loss"]
        ) / df["partnership_total_invested"]

    return df


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "loss_ratios.xlsm"
    df = load_dataset(path)
    print(f"Loaded {len(df)} rows, {df['entity_name'].nunique()} portfolio companies")
    print(df.head())
