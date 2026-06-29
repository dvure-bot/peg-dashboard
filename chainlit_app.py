"""
chainlit_app.py
Minimal example showing the caching pattern that fixes "tools taking
forever". The key rule: load_dataset() and to_parquet() run ONCE per file
upload, never per message. Every subsequent question reuses the cached
DataFrame already sitting in memory.
"""

import chainlit as cl
import data_loader
import report_writer


@cl.on_chat_start
async def start():
    files = await cl.AskFileMessage(
        content="Upload your portfolio Excel file to get started.",
        accept=["application/vnd.ms-excel",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"],
    ).send()

    msg = cl.Message(content="Loading and validating your data...")
    await msg.send()

    # Heavy work happens ONCE here, not per question
    df = data_loader.load_dataset(files[0].path, sheet_name="Portfolio")

    # Cache the DataFrame in the session - this is the fix
    cl.user_session.set("df", df)

    msg.content = (
        f"Loaded {len(df)} rows across "
        f"{df['period'].nunique()} period(s). Ask away."
    )
    await msg.update()


@cl.on_message
async def main(message: cl.Message):
    df = cl.user_session.get("df")
    if df is None:
        await cl.Message(content="Please upload a file first.").send()
        return

    async def call_llm(prompt: str) -> str:
        # wire this to your real model endpoint
        ...

    if "summary and trend analysis" in message.content.lower():
        report = report_writer.assemble_full_report(df, call_llm)
    else:
        import query_router
        label, func, kwargs = query_router.route(message.content)
        if func is None:
            await cl.Message(content="Couldn't match that to a known question type.").send()
            return
        result = func(df, **kwargs)
        report = report_writer.write_commentary(result, message.content, call_llm)

    await cl.Message(content=report).send()
