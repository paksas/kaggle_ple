import dataclasses
import datetime
import logging
import os
import pathlib
import re


LOGS_FOLDER = "runs"
RECORD_FORMAT = "%(asctime)s %(levelname)s %(message)s"
RECORD_START = r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) ([A-Z]+) "
RECORD_TIME_FORMAT = "%Y-%m-%d %H:%M:%S,%f"


@dataclasses.dataclass
class Record:
    """One record of a log."""

    time: datetime.datetime
    level: str
    message: str


@dataclasses.dataclass
class Log:
    """What the logger of a name wrote about a task: the text as written, and its records."""

    name: str
    task_id: str
    text: str
    records: list[Record]


_LOG_FOLDER: pathlib.Path | None = None


def set_log_folder(name: str | None) -> None:
    global _LOG_FOLDER
    if name is None:
        _LOG_FOLDER = None
    else:
        _LOG_FOLDER = pathlib.Path(f"{LOGS_FOLDER}/{name}")


def root_dir() -> pathlib.Path | None:
    return _LOG_FOLDER


def iteration_dir(iteration_index: int) -> pathlib.Path | None:
    if _LOG_FOLDER is None:
        return None
    return pathlib.Path(f"{_LOG_FOLDER}/iter_{iteration_index}")


def task_dir(project_task_id: str) -> pathlib.Path | None:
    if _LOG_FOLDER is None:
        return None
    return pathlib.Path(f"{_LOG_FOLDER}/task_{project_task_id}")


class LogManager:
    """Makes each logger once; all of them write into the folder of the current task or iteration, or of the run."""

    def __init__(self) -> None:
        self._loggers: list[logging.Logger] = []
        self._iteration_index: int | None = None
        self._task_id: str | None = None

    def new_logger(self, log_name: str) -> logging.Logger:
        """A logger that writes into the folder of the current task or iteration, or of the run before either."""
        managed_logger = logging.Logger(log_name)
        self._loggers.append(managed_logger)
        folder = self._current_folder()
        _write_into(managed_logger, folder)
        return managed_logger

    def set_iteration_index(self, iteration_index: int) -> None:
        """Starts the iteration: the loggers write into its folder until a task is set."""
        self._iteration_index = iteration_index
        self._task_id = None
        self._point_loggers()

    def set_task_id(self, task_id: str) -> None:
        """Starts the task: the loggers write into its folder until the next iteration starts."""
        self._task_id = task_id
        self._point_loggers()

    def _current_folder(self) -> pathlib.Path | None:
        if self._task_id is not None:
            return task_dir(self._task_id)
        if self._iteration_index is not None:
            return iteration_dir(self._iteration_index)
        return root_dir()

    def _point_loggers(self) -> None:
        folder = self._current_folder()
        for managed_logger in self._loggers:
            _write_into(managed_logger, folder)


def _write_into(managed_logger: logging.Logger, folder: pathlib.Path | None) -> None:
    """Closes the file the logger wrote into and points it at its file in the folder; None writes nowhere."""
    old_handlers = list(managed_logger.handlers)
    for old_handler in old_handlers:
        managed_logger.removeHandler(old_handler)
        old_handler.close()
    if folder is None:
        pass_through = logging.NullHandler()
        managed_logger.addHandler(pass_through)
        return
    os.makedirs(folder, exist_ok=True)
    log_path = folder / f"{managed_logger.name}.log"
    # The file appears only once the logger writes into it, so a folder holds only the logs it has.
    handler = logging.FileHandler(log_path, delay=True)
    formatter = logging.Formatter(RECORD_FORMAT)
    handler.setFormatter(formatter)
    managed_logger.addHandler(handler)

def read_logs(task_name: str) -> list[Log]:
    logs = []
    logs_folder = pathlib.Path(f"{LOGS_FOLDER}/{task_name}")

    for log_path in logs_folder.rglob("**/*.log"):
        text = log_path.read_text(errors="replace")
        pieces = re.split(RECORD_START, text, flags=re.MULTILINE)
        records = []
        for stamp, level, message_lines in zip(pieces[1::3], pieces[2::3], pieces[3::3]):
            time = datetime.datetime.strptime(stamp, RECORD_TIME_FORMAT)
            message = message_lines.removesuffix("\n")
            record = Record(time=time, level=level, message=message)
            records.append(record)
        log = Log(name=log_path.stem, task_id=log_path.parent.name, text=text, records=records)
        logs.append(log)
    return logs
