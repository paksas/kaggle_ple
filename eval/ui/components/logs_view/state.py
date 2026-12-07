import dataclasses
import datetime
import pathlib
import re
from typing import Self


@dataclasses.dataclass
class TaskLog:
    """What an agent logged while it worked on one task."""

    path: pathlib.Path
    description: str
    started: datetime.datetime
    ended: datetime.datetime
    last_level: str
    last_message: str
    text: str


@dataclasses.dataclass
class Agent:
    """An agent and what it logged, divided into the tasks it worked on, oldest first."""

    name: str
    task_logs: list[TaskLog]


@dataclasses.dataclass
class LogsState:
    """The logs the ui displays: the agents, the one that started first first."""

    agents: list[Agent]

    @classmethod
    def load(cls, log_folder: pathlib.Path) -> Self:
        """Reads every log in the folder, and in the folders inside it, that has a record."""
        task_logs_of_agents: dict[str, list[TaskLog]] = {}
        for log_path in log_folder.rglob("*.log"):
            # A log that is being written can end in the middle of a character.
            log_text = log_path.read_text(errors="replace")
        
            log_line_start_pattern = r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) ([A-Z]+) (.*)$"
            records = re.findall(
                log_line_start_pattern,
                log_text,
                flags=re.MULTILINE,
            )
            if not records:
                continue

            first_stamp, _, first_message = records[0]
            last_stamp, last_level, last_message = records[-1]
            started = datetime.datetime.strptime(first_stamp, "%Y-%m-%d %H:%M:%S,%f")
            ended = datetime.datetime.strptime(last_stamp, "%Y-%m-%d %H:%M:%S,%f")
            around_description = first_message.split("description: ", 1)
            description = around_description[-1]
            description = description.removesuffix("}")
            loaded_log = TaskLog(
                path=log_path,
                description=description,
                started=started,
                ended=ended,
                last_level=last_level,
                last_message=last_message,
                text=log_text,
            )
            # An agent's log of a task is the file named after the agent in the task's folder.
            agent_task_logs = task_logs_of_agents.setdefault(log_path.stem, [])
            agent_task_logs.append(loaded_log)

        agents = []
        for name, agent_task_logs in task_logs_of_agents.items():
            agent_task_logs.sort(key=lambda loaded_log: loaded_log.started)
            agent = Agent(name=name, task_logs=agent_task_logs)
            agents.append(agent)
        agents.sort(key=lambda agent: agent.task_logs[0].started)
        state = cls(agents)
        return state
