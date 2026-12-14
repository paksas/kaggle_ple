import inspect
import unittest
from unittest import mock

from eval import taskbridge
from harness import tools


class MethodAsToolTests(unittest.IsolatedAsyncioTestCase):

    def test_returned_callable_has_all_parameters_and_docstring(self):

        class FakeClass:

            def fake_method(self, arg1: int, arg2: str) -> float:
                """Some docstring"""
                return 1.

        instance = FakeClass()
        fake_function = tools.method_as_tool(instance.fake_method)

        docstring = inspect.getdoc(fake_function)
        signature = inspect.signature(fake_function)
        params = [(parameter.name, parameter.annotation) for parameter in signature.parameters.values()]
        return_type = signature.return_annotation
        result = fake_function(arg1=1, arg2="a")

        self.assertEqual(docstring, "Some docstring")
        self.assertEqual(params, [("arg1", int), ("arg2", str)])
        self.assertEqual(return_type, float)
        self.assertEqual(result, 1.)

    async def test_returned_async_callable_has_all_parameters_and_docstring(self):

        class FakeClass:

            async def fake_method(self, arg1: int, arg2: str) -> float:
                """Some docstring"""
                return 1.

        instance = FakeClass()
        fake_function = tools.async_method_as_tool(instance.fake_method)

        docstring = inspect.getdoc(fake_function)
        signature = inspect.signature(fake_function)
        params = [(parameter.name, parameter.annotation) for parameter in signature.parameters.values()]
        return_type = signature.return_annotation
        result = await fake_function(arg1=1, arg2="a")

        self.assertEqual(docstring, "Some docstring")
        self.assertEqual(params, [("arg1", int), ("arg2", str)])
        self.assertEqual(return_type, float)
        self.assertEqual(result, 1.)

    async def test_async_tool_returns_what_the_method_raises_as_text(self):
        method = mock.AsyncMock(side_effect=LookupError("there is no task 1"))
        tool = tools.async_method_as_tool(method)

        result = await tool()

        self.assertIn("there is no task 1", result)

    async def test_async_tool_raises_when_the_run_is_cancelled(self):
        method = mock.AsyncMock(side_effect=taskbridge.Cancelled())
        tool = tools.async_method_as_tool(method)

        with self.assertRaises(taskbridge.Cancelled):
            await tool()


if __name__ == "__main__":
    unittest.main()
