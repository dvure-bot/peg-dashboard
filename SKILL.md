---
name: loss-ratio-analysis
description: >
  Use this skill whenever the user asks a question about the Loss Ratios /
  Allocation portfolio dataset (alternative investments, PE/fund-of-fund
  data) — including portfolio performance, capital & allocation, vintage
  & timeline, manager-level, cross-dimensional, cross-manager benchmarking,
  data quality, or loss-ratio-specific questions — and/or asks for that
  analysis to be turned into an email or a written report. Triggers:
  "loss ratio", "JPM Multiple", "Exposed Total Invested", "Fund Manager
  performance", "vintage year", any portfolio company name, or a request
  to "draft an email" / "write a report" about portfolio/fund performance.
---

# Loss Ratio Analysis Skill

## What this skill does
Turns a question about the Loss Ratios – Allocation dataset into:
1. A deterministic, code-computed answer (no LLM arithmetic on raw rows)
2. A short narrative commentary
3. Optionally, a formatted email draft or a Word/PDF report

This skill never lets the model compute multiples, ratios, or aggregates
itself from raw spreadsheet rows. All math happens in `scripts/metrics.py`.
The model's job is interpretation and writing, not arithmetic.

## Required input
A single flat Excel/xlsm file (e.g. "Loss Ratios – Allocation Q4 2025") with
one row per (portfolio company × investment), containing — at minimum —
these columns (see `scripts/schema.py` for exact expected names/aliases):

- Current Entity Name, Current Entity GUID
- Fund Manager, Investment Name, Asset Class, Vehicle Type
- Initial Investment Date, Exit Date
- Partnership Total Invested, Partnership Return of Capital,
  Partnership Realized Gain/Loss, Investment Multiple
- Exposed Total Invested, Exposed Return of Capital,
  Exposed Realized Gain/Loss
- Calculated Multiple – Partnership, Multiple Check, JPM Multiple

**Loss definition:** JPM Multiple (or Investment Multiple if JPM Multiple
unavailable) < 1.0x = a loss position.

## Workflow (always follow this order)

1. **Load** — call `scripts/data_loader.load_dataset(path)`. This validates
   columns, parses dates, coerces numeric fields, and returns a clean
   DataFrame. Never read the raw file directly in a prompt.

2. **Route the question** — call `scripts/query_router.route(question)`.
   This maps free-text questions to one of the 8 analytical dimensions
   (Portfolio Performance, Capital & Allocation, Vintage & Timeline,
   Manager-Level, Cross-Dimensional, Cross-Manager Benchmarking, Data
   Quality, Loss Ratio Specific) and the matching function in
   `scripts/metrics.py`.

3. **Compute** — run the matched function(s) in `scripts/metrics.py`.
   These return small, structured JSON-able results (dicts/DataFrames),
   never raw row dumps.

4. **Narrate** — pass ONLY the structured result (not raw rows) to
   `scripts/report_writer.write_commentary(result, question)`, which
   calls the LLM with a fixed prompt template to produce a short
   narrative (headline, drivers, risk flags, ~120-180 words).

5. **Deliver** — if the user asked for an email or report, call
   `scripts/report_writer.to_email(...)` or `.to_report(...)` to format
   the final deliverable. Otherwise just return the narrative + the
   underlying numbers in a table.

## Hard rules
- Never let the LLM recompute a multiple, ratio, average, or count from
  raw rows — always route through `metrics.py`.
- Always show the underlying numbers alongside any narrative claim
  (e.g. "loss ratio of 18% (9 of 50 positions)") — no unsourced commentary.
- If `Multiple Check` is non-zero for any row included in an answer, flag
  it explicitly rather than silently using the reported multiple.
- Treat Fund Manager / portfolio company names as sensitive internal data;
  don't echo entire raw tables into emails — summarize.
- If the question can't be matched to one of the 8 dimensions, say so and
  ask the user to clarify rather than guessing an aggregation.

## Files in this skill
- `scripts/schema.py` — expected column names/aliases + dtypes
- `scripts/data_loader.py` — load & validate the Excel file
- `scripts/metrics.py` — all deterministic calculations (8 dimensions)
- `scripts/query_router.py` — maps questions → metric functions
- `scripts/report_writer.py` — LLM narrative + email/report formatting
- `scripts/agent.py` — CLI/chat entry point tying it all together
