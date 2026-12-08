import dataclasses
import datetime
import logging
import os
import pathlib
import re
import weakref


# What the loggers write by and read_logs reads by: the folder of the logs in the folder the
# harness works in, in it the folder of the task of the suite the harness works on, in that the
# folder of an iteration, the log of a name in the folder of what it is about, and how a record
# of a log is written.
LOGS_FOLDER = "runs"
# Who starts the harness for a task of the suite names the task in TASK_NAME; the evaluator
# does not say which task it is.
TASK_NAME = os.environ.get("TASK_NAME", "unnamed-task")
ITERATION_FOLDER = "iteration_{iteration_index}"
LOG_FILE = "{name}.log"
RECORD_FORMAT = "%(asctime)s %(levelname)s %(message)s"
# A record written in RECORD_FORMAT starts a line with its time and its level.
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


def new_logger(name: str, task_id: str) -> logging.Logger:
    log_folder = pathlib.Path(LOGS_FOLDER) / task_id
    logger = _new_file_logger(name=name, log_folder=log_folder)
    return logger


def new_iteration_logger(name: str, iteration_index: int) -> logging.Logger:
    """The logger of an agent whose work in the iteration is no task of the task list."""
    iteration_folder = ITERATION_FOLDER.format(iteration_index=iteration_index)
    log_folder = pathlib.Path(LOGS_FOLDER) / TASK_NAME / iteration_folder
    logger = _new_file_logger(name=name, log_folder=log_folder)
    return logger


def new_task_logger(name: str, iteration_index: int, task_id: str) -> logging.Logger:
    """The logger of an agent that works on a task of the task list in the iteration."""
    iteration_folder = ITERATION_FOLDER.format(iteration_index=iteration_index)
    # The agents that work on the task share its folder in the iteration's.
    log_folder = pathlib.Path(LOGS_FOLDER) / TASK_NAME / iteration_folder / task_id
    logger = _new_file_logger(name=name, log_folder=log_folder)
    return logger


def _new_file_logger(name: str, log_folder: pathlib.Path) -> logging.Logger:
    logger = logging.Logger(name)
    # FileHandler does not create the folder; the loggers of one task share it.
    os.makedirs(log_folder, exist_ok=True)
    log_file = LOG_FILE.format(name=name)
    log_path = log_folder / log_file
    handler = logging.FileHandler(log_path)
    formatter = logging.Formatter(RECORD_FORMAT)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    weakref.finalize(logger, handler.close)
    return logger


def read_logs(working_folder: pathlib.Path) -> list[Log]:
    """Reads what the loggers made here wrote while the harness worked in the folder."""
    logs = []
    logs_folder = working_folder / LOGS_FOLDER
    every_log = LOG_FILE.format(name="*")
    # A log is as deep as what it is about: a task's folder is in its iteration's.
    for log_path in logs_folder.rglob(every_log):
        # A log that is being written can end in the middle of a character.
        text = log_path.read_text(errors="replace")
        # What precedes the first record, then the time, the level and the message of each record.
        pieces = re.split(RECORD_START, text, flags=re.MULTILINE)
        records = []
        for stamp, level, message_lines in zip(pieces[1::3], pieces[2::3], pieces[3::3]):
            time = datetime.datetime.strptime(stamp, RECORD_TIME_FORMAT)
            message = message_lines.removesuffix("\n")
            record = Record(time=time, level=level, message=message)
            records.append(record)
        # The file is named after the logger and its folder after the task; an agent that worked
        # on no task of the list is known by the folder of its iteration.
        log = Log(name=log_path.stem, task_id=log_path.parent.name, text=text, records=records)
        logs.append(log)
    return logs
