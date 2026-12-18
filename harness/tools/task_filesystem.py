class ReadTaskFilesystem:

    def __init__(self, session):
        self._session = session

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
        return text

    async def is_file(self, path: str) -> str | None:
        """Check that the path is a file in the task container; returns the error if it is not.

        Args:
            path: the file to check
        """
        result = await self._session.read_result(path)
        error = result.get("error")
        return error


class WriteTaskFilesystem:

    def __init__(self, session):
        self._session = session

    async def write_file(self, path: str, content: str) -> str:
        """Create or overwrite a text file in the task container; parent folders are created.

        Args:
            path: the file to write
            content: the text to put in it
        """
        size = await self._session.write_file(path, content)
        return f"wrote {size} bytes to {path}"