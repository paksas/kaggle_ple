import functools
from typing import Awaitable, Callable

from eval import taskbridge


def method_as_tool(method: Callable[..., object]) -> Callable[..., object]:
    """Wraps an object's method as a tool the model can call."""

    # `method` already has its object bound, e.g. `project.add_task`. `wraps`
    # gives the function below the method's name, docstring and parameters.
    @functools.wraps(method)
    def tool(**args):
        try:
            result = method(**args)
        except taskbridge.Cancelled:
            # The run was stopped: that is not for the model to work around.
            raise
        except Exception as error:
            return f"error: {error}"
        return result

    return tool


def async_method_as_tool(method: Callable[..., Awaitable[object]]) -> Callable[..., Awaitable[object]]:
    """Wraps an object's async method as a tool the model can call."""

    # The same as `method_as_tool`, for a method that has to be awaited,
    # e.g. `task_bash.bash`.
    @functools.wraps(method)
    async def tool(**args):
        try:
            result = await method(**args)
        except taskbridge.Cancelled:
            raise
        except Exception as error:
            return f"error: {error}"
        return result

    return tool
