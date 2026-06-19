"""
agent.py
Orchestrator entry point for the Loss Ratio chatbot. This is the function
you wire into your GitHub Copilot agent framework as a "tool" or "skill
handler" - it takes a question (and optionally an output mode), runs the
deterministic pipeline, and returns the final deliverable.

This file deliberately has NO hardcoded LLM SDK calls - you pass in
`call_llm`, a callable(prompt: str) -> str, wired to whatever model
endpoint your Copilot framework exposes (Claude, GPT-4, etc).

Example wiring inside a Copilot agent / extension:

    from agent import answer_question

    def my_copilot_tool(question, dataset_path):
        return answer_question(
            question=question,
            dataset_path=dataset_path,
            call_llm=lambda prompt: copilot_chat_completion(prompt),
            output_mode="email",
        )
"""

import sys
import data_loader
import query_router
import report_writer


def answer_question(question: str, dataset_path: str, call_llm,
                     output_mode: str = "narrative", entity_name: str = None,
                     recipient: str = ""):
    """
    output_mode: "narrative" | "email" | "report"
    entity_name: if set, force a per-deal brief for this portfolio company
                 instead of routing the question (used for "write commentary
                 on Company X" style requests)
    """
    df = data_loader.load_dataset(dataset_path)

    if entity_name:
        import metrics as m
        result = m.deal_brief(df, entity_name)
        if result is None:
            return {"error": f"No entity found matching '{entity_name}'"}
        label = "Per-Deal Commentary"
    else:
        label, func, kwargs = query_router.route(question)
        if func is None:
            return {
                "error": (
                    "Could not match this question to a known analytical "
                    "dimension. Please clarify or rephrase — see SKILL.md "
                    "for the 8 supported categories."
                )
            }
        result = func(df, **kwargs)

    commentary = report_writer.write_commentary(result, question, call_llm)

    if output_mode == "email":
        subject = f"{label}: {question[:60]}"
        return report_writer.to_email(subject, commentary, result, recipient=recipient)
    elif output_mode == "report":
        return report_writer.to_report_section(label, commentary, result)
    else:
        return {
            "dimension": label,
            "commentary": commentary,
            "data": report_writer._to_jsonable(result),
        }


if __name__ == "__main__":
    # Simple CLI for local testing without a real LLM wired up yet.
    def fake_llm(prompt):
        return "[LLM commentary would appear here - wire up call_llm to your model endpoint]"

    if len(sys.argv) < 3:
        print("Usage: python agent.py <dataset_path> <question> [output_mode]")
        sys.exit(1)

    path, question = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "narrative"
    result = answer_question(question, path, fake_llm, output_mode=mode)
    print(result)
