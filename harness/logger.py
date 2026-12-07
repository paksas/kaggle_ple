import dataclasses
import datetime
import logging
import os
import pathlib
import re
import weakref


# What new_logger writes by and read_logs reads by: the folder of the logs in the folder the
# harness works in, the log of a name about a task in it, and how a record of a log is written.
LOGS_FOLDER = "runs"
LOG_FILE = "{task_id}/{name}.log"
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
    logger = logging.Logger(name)
    log_file = LOG_FILE.format(task_id=task_id, name=name)
    log_path = pathlib.Path(LOGS_FOLDER) / log_file
    # FileHandler does not create the folder; the loggers of one task share it.
    os.makedirs(log_path.parent, exist_ok=True)
    handler = logging.FileHandler(log_path)
    formatter = logging.Formatter(RECORD_FORMAT)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    weakref.finalize(logger, handler.close)
    return logger


def read_logs(working_folder: pathlib.Path) -> list[Log]:
    """Reads what the loggers made by new_logger wrote while the harness worked in the folder."""
    logs = []
    logs_folder = working_folder / LOGS_FOLDER
    every_log = LOG_FILE.format(task_id="*", name="*")
    for log_path in logs_folder.glob(every_log):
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
        # LOG_FILE names the folder after the task and the file after the logger.
        log = Log(name=log_path.stem, task_id=log_path.parent.name, text=text, records=records)
        logs.append(log)
    return logs
