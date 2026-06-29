"""
report_writer.py
Turns structured (already-computed) results into:
  - a short narrative commentary (LLM call, fixed prompt template)
  - a formatted email
  - a formatted report section

IMPORTANT: this module never passes raw rows to the LLM. It only passes
the small structured dict/DataFrame that metrics.py already computed.
The LLM's job is interpretation + writing, not arithmetic.

`call_llm` is injected so this works with any backend (Claude API,
GitHub Copilot's model endpoint, Azure OpenAI, etc.) - just pass a
callable(prompt: str) -> str.
"""

import json
import pandas as pd

NARRATIVE_SYSTEM_PROMPT = """You are a private equity portfolio analyst writing
internal commentary. You will be given:
1. The original question asked
2. A JSON object or table of ALREADY-COMPUTED numbers (do not recompute,
   do not estimate, do not invent any number not present in the data)

Write commentary that:
- States the headline finding in one sentence
- Cites the specific numbers given (no vague language like "several" or "many")
- Notes one likely driver or interpretation, clearly labeled as interpretation
- Flags any data-quality caveat if multiple_check_flagged or similar is true
- Is 100-180 words, plain prose, no headers, no bullet lists
- Never fabricates a number that isn't in the provided data
"""


def _to_jsonable(result):
    if isinstance(result, pd.DataFrame):
        return result.to_dict(orient="records")
    if isinstance(result, pd.Series):
        return result.to_dict()
    return result


def write_commentary(result, question: str, call_llm) -> str:
    """
    result: dict / DataFrame / Series already computed by metrics.py
    question: the original user question, for grounding
    call_llm: callable(prompt:str) -> str
    """
    payload = _to_jsonable(result)
    prompt = (
        f"{NARRATIVE_SYSTEM_PROMPT}\n\n"
        f"Question: {question}\n\n"
        f"Computed data:\n{json.dumps(payload, default=str, indent=2)}\n\n"
        "Write the commentary now."
    )
    return call_llm(prompt).strip()


def to_email(subject: str, commentary: str, result, recipient: str = "",
             sender_sign_off: str = "") -> dict:
    """Returns a dict with subject/body ready to drop into an email client/API."""
    payload = _to_jsonable(result)
    table_lines = []
    if isinstance(payload, list) and payload:
        keys = payload[0].keys()
        table_lines.append(" | ".join(keys))
        for row in payload[:15]:  # cap to keep emails readable
            table_lines.append(" | ".join(str(row.get(k, "")) for k in keys))
    elif isinstance(payload, dict):
        for k, v in payload.items():
            table_lines.append(f"{k}: {v}")

    body = (
        f"Hi{(' ' + recipient) if recipient else ''},\n\n"
        f"{commentary}\n\n"
        "Supporting figures:\n" + "\n".join(table_lines) + "\n\n"
        f"{sender_sign_off or 'Best regards'}\n"
    )
    return {"subject": subject, "body": body}


def assemble_full_report(df, call_llm) -> str:
    """
    Runs every section of the fund-of-funds summary/trend question through
    its OWN metric function and its OWN narrow LLM call - never one giant
    prompt over raw data. Each section's commentary is grounded only in
    that section's computed numbers, which is what prevents hallucination
    on a question this size.
    """
    import metrics_portfolio as mp

    sections = [
        ("Book Snapshot", mp.book_snapshot(df)),
        ("Strategy Breakdown", mp.strategy_breakdown(df)),
        ("Manager Concentration", mp.manager_concentration(df)),
        ("Vintage Exposure", mp.vintage_exposure(df)),
        ("Relationship & Entry Mix", mp.relationship_and_entry_mix(df)),
        ("Geography & Sector", mp.geography_sector_exposure(df)),
        ("Exit Performance by Strategy", mp.exit_performance_by_strategy(df)),
        ("QoQ NAV Bridge", mp.qoq_nav_bridge(df)),
        ("Year-over-Year Trend", mp.yoy_trend(df)),
        ("Multi-Year NAV Direction", mp.multi_year_direction(df)),
        ("Vintage Life-Stage Comparison", mp.vintage_life_stage_comparison(df)),
        ("Manager Growth & Track Record Trend", mp.manager_growth_and_track_record_trend(df)),
        ("Portfolio Concentration Trend", mp.concentration_creep(df)),
        ("Vintage Value Trend", mp.vintage_value_trend(df)),
        ("Strategy Mix Shift Over Time", mp.strategy_mix_shift(df)),
        ("Strategy Performance Comparison", mp.strategy_performance_comparison(df)),
    ]

    report_parts = []
    for heading, result in sections:
        commentary = write_commentary(
            result, question=f"Summarize: {heading}", call_llm=call_llm
        )
        report_parts.append(to_report_section(heading, commentary, result))

    return "\n\n---\n\n".join(report_parts)



    """Returns a Markdown section ready to paste into a report or feed into
    the docx skill for a formatted Word deliverable."""
    payload = _to_jsonable(result)
    md = [f"## {heading}\n", commentary, "\n"]
    if isinstance(payload, list) and payload:
        keys = list(payload[0].keys())
        md.append("| " + " | ".join(keys) + " |")
        md.append("|" + "---|" * len(keys))
        for row in payload:
            md.append("| " + " | ".join(str(row.get(k, "")) for k in keys) + " |")
    elif isinstance(payload, dict):
        for k, v in payload.items():
            md.append(f"- **{k}**: {v}")
    return "\n".join(md)
