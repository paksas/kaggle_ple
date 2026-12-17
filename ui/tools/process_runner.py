import os
import pathlib
import signal
import subprocess


class ProcessRunner:
    """Runs a process."""

    def __init__(
        self,
        command: list[str],
        working_folder: pathlib.Path,
        own_environment: dict[str, str],
    ) -> None:
        environment = {**os.environ, **own_environment}
        self._process = subprocess.Popen(
            command,
            cwd=working_folder,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def interrupt(self) -> None:
        """Interrupts the process the way Ctrl-C in its terminal would, unless it has ended."""
        self._process.send_signal(signal.SIGINT)

    def is_running(self) -> bool:
        """Whether the process has not ended yet."""
        exit_code = self._process.poll()
        return exit_code is None

    def wait(self) -> None:
        """Returns once the process has ended."""
        self._process.wait()
