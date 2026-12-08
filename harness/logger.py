import dataclasses
import datetime
import logging
import os
import pathlib
import re
import weakref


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


def general_dir() -> pathlib.Path | None:
    return _LOG_FOLDER


def iteration_dir(iteration_index: int) -> pathlib.Path | None:
    if _LOG_FOLDER is None:
        return None
    return pathlib.Path(f"{_LOG_FOLDER}/iter_{iteration_index}")


def task_dir(project_task_id: str) -> pathlib.Path | None:
    if _LOG_FOLDER is None:
        return None
    return pathlib.Path(f"{_LOG_FOLDER}/task_{project_task_id}")


def new_logger(log_name: str, dir: pathlib.Path | None) -> logging.Logger:
    logger = logging.Logger(log_name)
    if dir is None:
        pass_through = logging.NullHandler()
        logger.addHandler(pass_through)
        return logger
    os.makedirs(dir, exist_ok=True)
    log_path = dir / f"{log_name}.log"
    handler = logging.FileHandler(log_path)
    formatter = logging.Formatter(RECORD_FORMAT)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    weakref.finalize(logger, handler.close)
    return logger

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
