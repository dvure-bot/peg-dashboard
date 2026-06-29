"""
schema.py
Canonical column names + accepted aliases for the Loss Ratios - Allocation
dataset. Centralizing this means if the source file has slightly different
headers (extra spaces, "GP" instead of "Fund Manager", etc.) we can still
load it cleanly.
"""

# canonical_name -> list of acceptable header aliases (case-insensitive match)
COLUMN_ALIASES = {
    "entity_name":            ["Current Entity Name", "Entity Name", "Portfolio Company"],
    "entity_guid":            ["Current Entity GUID", "Entity GUID", "GUID"],
    "fund_manager":            ["Fund Manager", "GP", "General Partner"],
    "investment_name":         ["Investment Name", "Fund/Vehicle", "Vehicle"],
    "asset_class":             ["Asset Class"],
    "vehicle_type":            ["Vehicle Type"],
    "initial_investment_date": ["Initial Investment Date", "Investment Date"],
    "exit_date":               ["Exit Date"],
    "partnership_total_invested":     ["Partnership Total Invested"],
    "partnership_return_of_capital":  ["Partnership Return of Capital"],
    "partnership_realized_gain_loss": ["Partnership Realized Gain/Loss", "Partnership Realized Gain Loss"],
    "investment_multiple":     ["Investment Multiple"],
    "exposed_total_invested":         ["Exposed Total Invested"],
    "exposed_return_of_capital":      ["Exposed Return of Capital"],
    "exposed_realized_gain_loss":     ["Exposed Realized Gain/Loss", "Exposed Realized Gain Loss"],
    "calculated_multiple_partnership": ["Calculated Multiple - Partnership", "Calculated Multiple – Partnership"],
    "multiple_check":          ["Multiple Check"],
    "jpm_multiple":            ["JPM Multiple"],

    # --- Fund-of-funds / portfolio-level fields ---
    "period":                  ["Period", "Quarter", "As Of Date", "Reporting Period"],
    "portfolio_name":          ["Portfolio", "Portfolio Name"],
    "nav":                     ["NAV", "Net Asset Value", "Current Value"],
    "commitment_amount":       ["Commitment", "Commitment Amount", "Total Commitment"],
    "dry_powder":              ["Dry Powder", "Unfunded Commitment", "Remaining Commitment"],
    "strategy":                ["Strategy"],  # buyout / venture / growth / real estate / debt
    "geography":               ["Geography", "Region"],
    "sector":                  ["Sector", "Industry"],
    "entry_type":              ["Entry Type", "Investment Type"],  # primary / secondary / co-investment / direct
    "relationship_status":     ["Relationship Status", "New/Existing Manager"],  # new vs existing GP relationship
    "exit_status":             ["Exit Status", "Realized/Unrealized"],
}

# Strategies expected in the data - used for grouping/validation
STRATEGIES = ["Buyout", "Venture", "Growth", "Real Estate", "Debt"]
ENTRY_TYPES = ["Primary", "Secondary", "Co-Investment", "Direct"]


# Columns we cannot proceed without
REQUIRED = [
    "entity_name", "fund_manager", "asset_class", "vehicle_type",
    "initial_investment_date",
    "exposed_total_invested", "exposed_return_of_capital",
    "exposed_realized_gain_loss",
]

DATE_COLUMNS = ["initial_investment_date", "exit_date"]

NUMERIC_COLUMNS = [
    "partnership_total_invested", "partnership_return_of_capital",
    "partnership_realized_gain_loss", "investment_multiple",
    "exposed_total_invested", "exposed_return_of_capital",
    "exposed_realized_gain_loss", "calculated_multiple_partnership",
    "multiple_check", "jpm_multiple",
    "nav", "commitment_amount", "dry_powder",
]

PERIOD_COLUMN = "period"  # used to distinguish quarters within the same file

LOSS_THRESHOLD = 1.0  # JPM Multiple (or Investment Multiple fallback) below this = loss
