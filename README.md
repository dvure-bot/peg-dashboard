# Loss Ratio Chatbot — Agentic Framework

## What's here
```
SKILL.md                  <- instructions for the agent (read this first)
scripts/
  schema.py                <- canonical column names/aliases
  data_loader.py            <- loads & validates the Excel/xlsm file
  metrics.py                 <- ALL math, across the 8 analytical dimensions
  query_router.py           <- maps a question -> the right metric function
  report_writer.py          <- LLM narrative + email/report formatting
  agent.py                  <- orchestrator / entry point
```

## Design principle
**The LLM never does arithmetic on raw data.** Every number that appears in
a narrative, email, or report comes out of `metrics.py`, which is plain
pandas code you can unit-test and trust. The LLM's only job is turning an
already-computed JSON result into readable prose. This matters a lot for
PE data — wrong multiples or loss ratios in an email to stakeholders is a
real risk.

## Wiring into GitHub Copilot
Your Copilot agent framework needs one thing from you: a function with the
signature `call_llm(prompt: str) -> str` that hits whatever chat completion
endpoint Copilot exposes (could be the underlying GPT-4/Claude model, an
Azure OpenAI deployment, etc — whatever your environment authenticates as).

Then register `answer_question` from `agent.py` as a tool/skill:

```python
from agent import answer_question

def loss_ratio_tool(question: str, output_mode: str = "narrative"):
    return answer_question(
        question=question,
        dataset_path="/path/to/Loss Ratios - Allocation Q4 2025.xlsm",
        call_llm=your_copilot_completion_function,
        output_mode=output_mode,   # "narrative" | "email" | "report"
    )
```

Point your Copilot agent's tool/function-calling config at `loss_ratio_tool`
and give it the description text from `SKILL.md`'s frontmatter so the model
knows when to invoke it.

## For per-deal commentary specifically
Call with `entity_name` set:

```python
answer_question(
    question="Write a commentary on this company's performance",
    dataset_path=path,
    call_llm=call_llm,
    output_mode="email",
    entity_name="Acme Holdings",
)
```

This pulls a compact `deal_brief` (numbers only, no raw rows) and generates
narrative + email formatting from that.

## Testing without a real LLM
`agent.py` has a CLI mode with a fake LLM stub so you can verify the
routing/math pipeline before wiring up your real model endpoint:

```bash
python agent.py "Loss Ratios.xlsm" "What is the overall loss ratio?" narrative
```

## Extending
- New question type? Add a row to `ROUTES` in `query_router.py` pointing
  at a new (or existing) function in `metrics.py`.
- New output format (e.g. PDF)? Add a `to_pdf()` function to
  `report_writer.py` following the same pattern as `to_email`.
- If your actual file has multiple rows per entity (e.g. quarterly history),
  update `deal_brief()` in `metrics.py` to aggregate or pick the latest
  period rather than `.iloc[0]`.

## A note on the source data
This framework was built around field definitions and training questions
that referenced an internal JPMorganChase dataset. Before connecting this
to a live mailbox or report pipeline, confirm with your team that this use
case and the underlying file are cleared for that purpose.
