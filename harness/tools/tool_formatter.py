import ast
import functools
import inspect
from typing import Awaitable, Callable

from harness.models import ToolCall


def tool_call_to_str(tool_call: ToolCall) -> str:
    tool = tool_call.func
    name = tool.__name__
    formatted_arguments = []
    for argument_name, value in tool_call.keywords.items():
        formatted_arguments.append(f"{argument_name}={value!r}")
    arguments_text = ", ".join(formatted_arguments)
    return f"{name}({arguments_text})"


def str_to_tool_call(
    call_text: str, call_tools: list[Callable[..., Awaitable[str | None]]]
) -> ToolCall:
    """Makes the call that tool_call_to_str wrote."""
    call = ast.parse(call_text, mode="eval").body
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
        raise ValueError(f"this is not a call that tool_call_to_str wrote: {call_text}")
    arguments = {keyword.arg: ast.literal_eval(keyword.value) for keyword in call.keywords if keyword.arg}
    tools_by_name = {tool.__name__: tool for tool in call_tools}
    tool = tools_by_name[call.func.id]
    # Raises when the arguments are not the tool's.
    inspect.signature(tool).bind(**arguments)
    return functools.partial(tool, **arguments)
