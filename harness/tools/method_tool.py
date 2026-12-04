import functools
from typing import Callable


def method_as_tool(method: Callable[..., object]) -> Callable[..., object]:
    """Wraps an object's method as a tool the model can call."""

    # `method` already has its object bound, e.g. `project.add_task`. `wraps`
    # gives the function below the method's name, docstring and parameters.
    @functools.wraps(method)
    def tool(**args):
        result = method(**args)
        return result

    return tool
