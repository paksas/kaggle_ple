"""The agent loop: Claude Opus 5.5 over the Anthropic Messages API.

The model gets the task and the tools in tools.py. Each tool call runs in the
task container and its result goes back to the model, until the model replies
without calling a tool. That reply is the final message.
"""

import asyncio
import os
import re

import anthropic

from harness import prompts
from harness import tools

# The evaluator sets MODEL_NAME (e.g. "claude-opus-5-5") plus ANTHROPIC_BASE_URL
# and ANTHROPIC_API_KEY, which the SDK reads on its own.
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("REASONING_EFFORT", "max")  # low | medium | high | xhigh | max
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "64000"))

WRAP_UP_SEC = 300  # ask for the summary this long before the time limit
MAX_NUDGES = 3  # "continue" prompts in a row before giving up
RETRY_WAITS = (5, 15, 30, 60, 120)  # after the SDK's own quick retries
CONTEXT_FULL = re.compile(r"prompt is too long|context.?(length|window)|exceed[^.]{0,40}token", re.I)

# Streaming keeps the connection alive during long thinking; the egress proxy
# drops connections idle for 30 minutes.
client = anthropic.AsyncAnthropic(max_retries=5, timeout=1800)


def with_cache_marks(messages):
    """Copy of `messages` with a cache breakpoint on the newest message's last block."""
    out = list(messages)
    last = out[-1]
    content = last["content"]
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    content = list(content)
    content[-1] = {**content[-1], "cache_control": {"type": "ephemeral"}}
    out[-1] = {**last, "content": content}
    return out


async def call_model(session, system, messages, wrap_up):
    async with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_OUTPUT_TOKENS,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=with_cache_marks(messages),
        tools=tools.TOOLS,
        tool_choice={"type": "none"} if wrap_up else {"type": "auto"},
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT},
    ) as stream:
        reply = await stream.get_final_message()
    u = reply.usage
    cache_read = u.cache_read_input_tokens or 0
    await session.usage(
        MODEL,
        u.input_tokens + cache_read + (u.cache_creation_input_tokens or 0),
        u.output_tokens,
        cache_read,
    )
    return reply


def shorten(messages):
    """Frees context: drops images and cuts long text in the older half of tool results."""
    changed = False
    for m in messages[: len(messages) // 2]:
        if m["role"] != "user" or isinstance(m["content"], str):
            continue
        for block in m["content"]:
            if block.get("type") != "tool_result" or isinstance(block.get("content"), str):
                continue
            new = []
            for part in block["content"]:
                if part["type"] == "image":
                    new.append({"type": "text", "text": "[image removed to save context; view it again if needed]"})
                    changed = True
                elif part["type"] == "text" and len(part["text"]) > 2000:
                    new.append({"type": "text", "text": part["text"][:1000] + "\n[... cut to save context]"})
                    changed = True
                else:
                    new.append(part)
            block["content"] = new
    return changed


async def recover(session, messages, exc, waits):
    """Returns True if the failed call should be retried."""
    status = getattr(exc, "status_code", None)
    if status == 400 and CONTEXT_FULL.search(str(exc)):
        await session.log("context full: shortening old tool results")
        return shorten(messages)
    retryable = status is None or status in (408, 409, 429, 529) or status >= 500
    wait = next(waits, None)
    if not retryable or wait is None:
        return False
    await session.log(f"model call failed ({str(exc)[:200]}); retrying in {wait} s")
    await asyncio.sleep(wait)
    return True


async def run_tools(session, tool_uses):
    """Runs the turn's tool calls concurrently and returns the tool_result blocks."""

    async def one(block):
        await session.log(f"{block.name} {str(block.input)[:200]}")
        content = await tools.run(session, block.name, block.input)
        if isinstance(content, str):
            content = [{"type": "text", "text": content or "(no output)"}]
        return {"type": "tool_result", "tool_use_id": block.id, "content": content}

    return list(await asyncio.gather(*(one(b) for b in tool_uses)))


def add_user_text(messages, text):
    """Appends text to the newest user message (the API expects user/assistant turns to alternate)."""
    last = messages[-1]
    if last["role"] != "user":
        messages.append({"role": "user", "content": text})
        return
    content = last["content"]
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    last["content"] = [*content, {"type": "text", "text": text}]


async def solve(session):
    system = prompts.SYSTEM.format(workdir=session.workdir)
    messages = [{"role": "user", "content": session.instruction}]
    nudges, waits, wrapped = 0, iter(RETRY_WAITS), False

    while True:
        left = session.time_left()  # None when untimed
        wrap_up = left is not None and left < WRAP_UP_SEC
        if wrap_up and not wrapped:
            add_user_text(messages, prompts.WRAP_UP)
            wrapped = True

        timeout = None if left is None or wrap_up else left - WRAP_UP_SEC
        try:
            reply = await asyncio.wait_for(call_model(session, system, messages, wrap_up), timeout)
        except asyncio.TimeoutError:
            continue  # the loop now enters wrap-up
        except anthropic.APIError as exc:
            if await recover(session, messages, exc, waits):
                continue
            raise
        waits = iter(RETRY_WAITS)

        text = "".join(b.text for b in reply.content if b.type == "text")
        if text:
            session.final_message = text
        if not reply.content:  # empty reply: ask again
            nudges += 1
            if nudges > MAX_NUDGES:
                return session.final_message
            continue
        # Send the turn back exactly as returned: thinking blocks carry signatures.
        messages.append({
            "role": "assistant",
            "content": [b.model_dump(mode="json", exclude_none=True) for b in reply.content],
        })

        tool_uses = [b for b in reply.content if b.type == "tool_use"]
        if tool_uses:
            nudges = 0
            results = await run_tools(session, tool_uses)
            left = session.time_left()
            if left is not None:
                results.append({"type": "text", "text": f"[{int(left // 60)} minutes left]"})
            messages.append({"role": "user", "content": results})
            continue

        finished = reply.stop_reason in ("end_turn", "refusal") and text
        if wrap_up or finished or nudges >= MAX_NUDGES:
            return session.final_message
        nudges += 1
        cut = reply.stop_reason == "max_tokens"
        messages.append({"role": "user", "content": prompts.CONTINUE_CUT if cut else prompts.CONTINUE_IDLE})
