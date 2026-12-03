"""Tools the model can call. Each one acts on the task container.

A tool is a method of Container with a docstring. The model is told its name,
its docstring and its parameters, and gets to see the text it returns. Add a
tool by writing another method and listing it in harness.py.
"""

RESULT_CHARS = 20_000  # longer text results lose their middle


def clip(text: str) -> str:
    """Cuts the middle out of a text longer than RESULT_CHARS."""
    if len(text) <= RESULT_CHARS:
        return text
    half = RESULT_CHARS // 2
    return f"{text[:half]}\n[... {len(text) - RESULT_CHARS} characters cut ...]\n{text[-half:]}"


class Container:
    """The task container, reached through the evaluator's session."""

    def __init__(self, session):
        self._session = session

    async def bash(self, command: str, timeout_sec: int = 120) -> str:
        """Run a bash command in the task container and return its exit code and output.

        Args:
            command: the command to run
            timeout_sec: time limit in seconds (default 120, max 600)
        """
        stated_limit = self._session.limits.get("exec_timeout_sec")
        limit_sec = int(stated_limit or 600)
        asked_sec = int(timeout_sec or 120)
        capped_sec = min(asked_sec, limit_sec)
        allowed_sec = max(1, capped_sec)
        result = await self._session.exec(command, timeout_sec=allowed_sec)
        timed_out = result.get("timed_out")
        note = " (timed out)" if timed_out else ""
        report = clip(f"exit code {result['exit_code']}{note}\n{result['output']}")
        return report

    async def read_file(self, path: str) -> str:
        """Read a text file from the task container.

        Args:
            path: the file to read
        """
        data = await self._session.read_file(path)
        is_png = data[:8] == b"\x89PNG\r\n\x1a\n"
        is_jpeg = data[:3] == b"\xff\xd8\xff"
        if is_png or is_jpeg:
            return "error: this is an image, not a text file"
        text = data.decode("utf-8", "replace")
        clipped = clip(text)
        return clipped

    async def write_file(self, path: str, content: str) -> str:
        """Create or overwrite a text file in the task container; parent folders are created.

        Args:
            path: the file to write
            content: the text to put in it
        """
        size = await self._session.write_file(path, content)
        return f"wrote {size} bytes to {path}"
