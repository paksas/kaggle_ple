import dataclasses
import datetime
import pathlib
import re

from rich import bar
from rich import console
from rich import table


@dataclasses.dataclass
class TaskSpan:
    task_id: str
    agent: str
    description: str
    started: datetime.datetime
    ended: datetime.datetime


def read_task_span(log_path: pathlib.Path) -> TaskSpan:
    """Reads who worked on which task and when from the log at runs/{task_id}/{agent}.log."""
    log_text = log_path.read_text()
    # A record starts with the logger's time and level; the other lines continue a record's message.
    stamps = re.findall(
        r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) [A-Z]+ ", log_text, flags=re.MULTILINE
    )
    started = datetime.datetime.strptime(stamps[0], "%Y-%m-%d %H:%M:%S,%f")
    ended = datetime.datetime.strptime(stamps[-1], "%Y-%m-%d %H:%M:%S,%f")

    lines = log_text.splitlines()
    first_line = lines[0]
    around_description = first_line.split("description: ", 1)
    description = around_description[-1]
    description = description.removesuffix("}")

    task_span = TaskSpan(
        task_id=log_path.parent.name,
        agent=log_path.stem,
        description=description,
        started=started,
        ended=ended,
    )
    return task_span


def read_task_spans(runs_folder: pathlib.Path) -> list[TaskSpan]:
    """Reads every task log under the folder, the task taken first coming first."""
    log_paths = runs_folder.glob("*/*.log")
    task_spans = [read_task_span(log_path) for log_path in log_paths]
    task_spans.sort(key=lambda task_span: task_span.started)
    return task_spans


def gantt(task_spans: list[TaskSpan]) -> table.Table:
    """Draws a row per task, with a bar where the task ran on the time axis all rows share."""
    if not task_spans:
        raise ValueError("there are no task logs to draw")
    starts = [task_span.started for task_span in task_spans]
    ends = [task_span.ended for task_span in task_spans]
    axis_start = min(starts)
    axis_end = max(ends)
    axis_span = axis_end - axis_start
    axis_seconds = axis_span.total_seconds()

    gantt_table = table.Table(expand=True)
    gantt_table.add_column("task")
    gantt_table.add_column("agent")
    # The description and the timeline share the width the first two columns leave.
    gantt_table.add_column("description", no_wrap=True, overflow="ellipsis", ratio=1)
    gantt_table.add_column(f"{axis_start:%H:%M:%S} to {axis_end:%H:%M:%S}", ratio=1)
    for task_span in task_spans:
        since_axis_start = task_span.started - axis_start
        until_end = task_span.ended - axis_start
        begin_seconds = since_axis_start.total_seconds()
        end_seconds = until_end.total_seconds()
        timeline = bar.Bar(size=axis_seconds, begin=begin_seconds, end=end_seconds)
        # The first characters of the id are enough to find the task's folder.
        short_task_id = task_span.task_id[:8]
        gantt_table.add_row(short_task_id, task_span.agent, task_span.description, timeline)
    return gantt_table


def main() -> None:
    runs_folder = pathlib.Path("./runs")
    task_spans = read_task_spans(runs_folder)
    gantt_table = gantt(task_spans)
    gantt_console = console.Console()
    gantt_console.print(gantt_table)


if __name__ == "__main__":
    main()
