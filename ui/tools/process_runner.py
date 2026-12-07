import os
import pathlib
import signal
import subprocess


class ProcessRunner:
    """Runs a process, with what it prints going to a file."""

    def __init__(
        self,
        command: list[str],
        working_folder: pathlib.Path,
        own_environment: dict[str, str],
        output_path: pathlib.Path,
    ) -> None:
        # Python holds back what it prints to a file unless it is told not to.
        environment = {**os.environ, **own_environment, "PYTHONUNBUFFERED": "1"}
        with open(output_path, "wb") as output:
            # The process keeps the file open for itself.
            self._process = subprocess.Popen(
                command,
                cwd=working_folder,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
            )

    def interrupt(self) -> None:
        """Interrupts the process the way Ctrl-C in its terminal would, unless it has ended."""
        self._process.send_signal(signal.SIGINT)

    def wait(self) -> None:
        """Returns once the process has ended."""
        self._process.wait()
