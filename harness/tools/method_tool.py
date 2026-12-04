import functools
from typing import Awaitable, Callable


def method_as_tool(method: Callable[..., object]) -> Callable[..., Awaitable[str]]:
    """Wraps an object's method as a tool the model can call."""

    # `method` already has its object bound, e.g. `project.add_task`. `wraps`
    # gives the function below the method's name, docstring and parameters.
    # The agent loop awaits a tool and logs what it returned, so the function
    # is async and returns the method's result as text.
    @functools.wraps(method)
    async def tool(**args) -> str:
        result = method(**args)
        text = str(result)
        return text

    return tool
