import dataclasses
import datetime
import re
from typing import Self

from harness import logger

# An agent's briefing ends with the task it took, under this heading.
_TASK_HEADING = "Your task:\n"


@dataclasses.dataclass
class TaskLog:
    """What an agent logged while it worked on one task."""

    task_id: str
    description: str
    started: datetime.datetime
    ended: datetime.datetime
    working: bool
    last_level: str
    last_message: str
    text: str


def _task_logs(log: logger.Log, run_started: datetime.datetime | None) -> list[TaskLog]:
    """The log divided where its agent took a task, so each time it took one has a task log."""
    record_matches = re.finditer(logger.RECORD_START, log.text, flags=re.MULTILINE)
    record_offsets = [record_match.start() for record_match in record_matches]
    text_offsets = record_offsets + [len(log.text)]
    # What came before an agent first took a task is a part too: the session logs no tasks at all.
    part_starts = [
        record_index
        for record_index, record in enumerate(log.records)
        if record_index == 0 or record.message.startswith("took the task:")
    ]
    part_ends = part_starts[1:] + [len(log.records)]

    task_logs = []
    for part_start, part_end in zip(part_starts, part_ends):
        part_records = log.records[part_start:part_end]
        part_text = log.text[text_offsets[part_start] : text_offsets[part_end]]
        first_record = part_records[0]
        last_record = part_records[-1]
        # A message can go on for lines; the first says what it is about.
        last_message, _, _ = last_record.message.partition("\n")
        around_briefing = first_record.message.split("description: ", 1)
        briefing = around_briefing[-1]
        briefing = briefing.removesuffix("}")
        _, _, task = briefing.rpartition(_TASK_HEADING)
        description, _, _ = task.partition("\n")
        # An agent's last message about a task says how the task ended; an error ends it too.
        closing_messages = ("finished the task:", "ran out of time on the task:")
        said_how_it_ended = last_message.startswith(closing_messages)
        failed = last_record.level == "ERROR"
        task_ended = said_how_it_ended or failed
        # Only the run the ui runs now works on tasks: what an earlier run left open ended with it.
        in_running_run = run_started is not None and first_record.time >= run_started
        task_log = TaskLog(
            task_id=log.task_id,
            description=description,
            started=first_record.time,
            ended=last_record.time,
            working=in_running_run and not task_ended,
            last_level=last_record.level,
            last_message=last_message,
            text=part_text,
        )
        task_logs.append(task_log)
    return task_logs


@dataclasses.dataclass
class AgentLog:
    """An agent and what it logged, divided into the tasks it worked on, oldest first."""

    name: str
    task_logs: list[TaskLog]


@dataclasses.dataclass
class LogsState:
    """The logs the ui displays: the agents, the one that started first first."""

    def __init__(self, agent_log: list[AgentLog] = []) -> None:
        self.agent_logs: list[AgentLog] = agent_log

    @classmethod
    def load(cls, task_suite_task_name: str, run_started: datetime.datetime | None) -> Self:
        """The logs the harness's loggers wrote while it worked in the folder; run_started is when
        the harness the ui runs started, None while none runs."""
        logs = logger.read_logs(task_suite_task_name)
        task_logs_of_agents: dict[str, list[TaskLog]] = {}
        for log in logs:
            loaded_logs = _task_logs(log, run_started)
            # The logger of an agent has the agent's name.
            agent_task_logs = task_logs_of_agents.setdefault(log.name, [])
            agent_task_logs.extend(loaded_logs)

        agents = []
        for name, agent_task_logs in task_logs_of_agents.items():
            # A log with no records has no tasks to show.
            if not agent_task_logs:
                continue
            agent_task_logs.sort(key=lambda loaded_log: loaded_log.started)
            agent = AgentLog(name=name, task_logs=agent_task_logs)
            agents.append(agent)
        agents.sort(key=lambda agent: agent.task_logs[0].started)
        state = cls(agents)
        return state
