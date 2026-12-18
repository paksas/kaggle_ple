"""Claude over the Anthropic Messages API.

Usage:
    claude = ClaudeModel()
    tools = [task_bash.bash, method_as_tool(project.add_task)]  # functions or bound methods
    completion = await claude.complete(prompt="My instruction", tools=tools, log=log)
    print(completion.response)
    for tool_call in completion.tool_calls:
        result = await tool_call()
"""

from collections.abc import Callable
import dataclasses
import functools
import inspect
import logging
from typing import Any, Awaitable

import anthropic

RETRIES = 40  # the SDK waits up to 8 s between tries: about five minutes in all
TIMEOUT_SEC = 1800  # for one whole reply; the evaluator's proxy drops a connection idle this long
JSON_SCHEMAS = {
    str: {"type": "string"},
    int: {"type": "integer"},
    float: {"type": "number"},
    bool: {"type": "boolean"},
    list[str]: {"type": "array", "items": {"type": "string"}},
}

# A tool with its arguments filled in.
ToolCall = functools.partial[Awaitable[str | None]]


@dataclasses.dataclass(frozen=True)
class Usage:
    """Tokens one completion used."""
    input_tokens: int  # all input: fresh, read from cache and written to cache
    output_tokens: int
    cache_read_tokens: int  # the part of input_tokens that was read from cache


@dataclasses.dataclass(frozen=True)
class CompletionResponse:
    """What the model answered to one prompt."""

    response: str  # the text the model wrote
    tool_calls: list[ToolCall]  # each one is a tool with the model's arguments filled in
    usage: Usage
    thinking: str = ""  # the summary of what the model thought before it answered; adaptive thinking can skip it


class ClaudeModel:

    def __init__(
        self,
        model: str = "claude-opus-5-5",
        effort: str = "max",
        max_output_tokens: int = 64000,
    ):
        """
        Args:
            model: model id
            effort: is low, medium, high, xhigh or max.
            max_output_tokens: maximum no of tokens the model is allowed to return

        Side effects:
            The SDK reads the API's address and key from the environment.
        """
        self._model = model
        self._effort = effort
        self._max_output_tokens = max_output_tokens
        self._client = anthropic.AsyncAnthropic(max_retries=RETRIES, timeout=TIMEOUT_SEC)

    async def complete(self, prompt: str, tools: list[Callable], log: logging.Logger) -> CompletionResponse:
        """
        Sends the prompt to the model once and returns what it answered. Calls no tool.

        Args:
            prompt: what the model is asked
            tools: what the model may ask to call; with none, it can only write
            log: where the reason the model stopped and its output tokens are recorded

        Returns:
            The text the model wrote and the tool calls it asked for.
        """
        user_message = {"role": "user", "content": prompt}
        request: dict[str, Any] = {
            "model": self._model,
            "max_tokens": self._max_output_tokens,
            "messages": [user_message],
            "thinking": {"type": "adaptive", "display": "summarized"},
            "output_config": {"effort": self._effort},
        }
        if tools:
            descriptions = _tool_descriptions(tools)
            request["tools"] = descriptions
        reply = await self._client.messages.create(**request)
        log.debug("the model stopped: %s, after %d output tokens", reply.stop_reason, reply.usage.output_tokens)
        for block in reply.content:
            if block.type == "thinking":
                log.debug("the model thought:\n%s", block.thinking)

        response = "".join(block.text for block in reply.content if block.type == "text")
        thinking = "\n\n".join(block.thinking for block in reply.content if block.type == "thinking")
        calls = _tool_calls(reply, tools)
        usage = _usage(reply.usage)
        completion = CompletionResponse(response, calls, usage, thinking)
        return completion


def _tool_descriptions(tools: list[Callable]) -> list[dict]:
    """Describes functions to the model as tools it may ask to call.

    A tool goes by the function's name, parameters and docstring.
    """
    descriptions = []
    for tool in tools:
        signature = inspect.signature(tool)
        properties = {}
        required = []
        for parameter in signature.parameters.values():
            properties[parameter.name] = JSON_SCHEMAS[parameter.annotation]
            if parameter.default is inspect.Parameter.empty:
                required.append(parameter.name)
        docstring = inspect.getdoc(tool)
        description = {
            "name": tool.__name__,
            "description": docstring,
            "input_schema": {"type": "object", "properties": properties, "required": required},
        }
        descriptions.append(description)
    return descriptions


def _tool_calls(
    reply: anthropic.types.Message, tools: list[Callable]
) -> list[ToolCall]:
    """Converts model's response into tool calls"""
    tools_by_name = {}
    for tool in tools:
        tools_by_name[tool.__name__] = tool
    calls: list[ToolCall] = []
    for block in reply.content:
        if block.type != "tool_use":
            continue
        if block.name in tools_by_name:
            tool = tools_by_name[block.name]
            call = functools.partial(tool, **block.input)
        else:
            call = functools.partial(_no_such_tool, name=block.name)
        calls.append(call)
    return calls


async def _no_such_tool(name: str) -> str:
    """Stands in for a tool the model asked for by a name that no tool has."""
    raise LookupError(f"there is no tool named {name}")


def _usage(reported: anthropic.types.Usage) -> Usage:
    """The API's token counts for one call as a Usage."""
    cache_read = reported.cache_read_input_tokens or 0
    cache_written = reported.cache_creation_input_tokens or 0
    all_input = reported.input_tokens + cache_read + cache_written
    usage = Usage(all_input, reported.output_tokens, cache_read)
    return usage
