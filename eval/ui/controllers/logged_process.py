import logging
import os
import pathlib
import select
import signal
import subprocess


class LoggedProcess:
    """A process whose output goes to a log, a record for each line, in the agents' log format."""

    def __init__(
        self,
        description: str,
        command: list[str],
        working_folder: pathlib.Path,
        own_environment: dict[str, str],
        log_path: pathlib.Path,
    ) -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_file = logging.FileHandler(log_path)
        record_format = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        self._log_file.setFormatter(record_format)
        self._log = logging.Logger(log_path.stem, level=logging.INFO)
        self._log.addHandler(self._log_file)
        self._log.info(description)

        # Python holds back what it prints to a pipe unless it is told not to.
        environment = {**os.environ, **own_environment, "PYTHONUNBUFFERED": "1"}
        self._output, process_end = os.pipe()
        self._process = subprocess.Popen(
            command,
            cwd=working_folder,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=process_end,
            stderr=process_end,
        )
        # The process has its end of the pipe; while it is open here too, the output never ends.
        os.close(process_end)
        self._unfinished_line = b""
        self.ended = False

    def log_new_output(self) -> None:
        """Logs what the process printed since the last call and, once it ended, how it ended."""
        if self.ended:
            return
        readable, _, _ = select.select([self._output], [], [], 0)
        if not readable:
            return
        new_output = os.read(self._output, 65536)
        if new_output:
            output = self._unfinished_line + new_output
            lines = output.split(b"\n")
            self._unfinished_line = lines.pop()
            for line in lines:
                line_text = line.decode(errors="replace")
                self._log.info(line_text)
            return

        # An output that is readable and has nothing to read was closed: the process has ended.
        if self._unfinished_line:
            last_line_text = self._unfinished_line.decode(errors="replace")
            self._log.info(last_line_text)
        exit_code = self._process.wait()
        if exit_code == 0:
            self._log.info("ended")
        else:
            self._log.error("ended with exit code %d", exit_code)
        os.close(self._output)
        self._log_file.close()
        self.ended = True

    def interrupt(self) -> None:
        """Interrupts the process the way Ctrl-C in its terminal would."""
        # A process that has ended by itself cannot be signalled.
        exit_code = self._process.poll()
        if exit_code is None:
            self._process.send_signal(signal.SIGINT)
