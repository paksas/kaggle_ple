import dataclasses
import datetime
from typing import Self

from harness import logger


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
    def load(cls, task_suite_task_name: str) -> Self:
        """The logs the harness's loggers wrote while it worked in the folder."""
        task_logs_of_agents: dict[str, list[TaskLog]] = {}
        logs = logger.read_logs(task_suite_task_name)
        for log in logs:
            if not log.records:
                continue

            first_record = log.records[0]
            last_record = log.records[-1]
            # A message can go on for lines; the first says what it is about.
            first_message, _, _ = first_record.message.partition("\n")
            last_message, _, _ = last_record.message.partition("\n")
            around_description = first_message.split("description: ", 1)
            description = around_description[-1]
            description = description.removesuffix("}")
            # An agent's last message about a task says how the task ended; an error ends it too.
            closing_messages = ("finished the task:", "ran out of time on the task:")
            said_how_it_ended = last_message.startswith(closing_messages)
            task_ended = said_how_it_ended or last_record.level == "ERROR"
            loaded_log = TaskLog(
                task_id=log.task_id,
                description=description,
                started=first_record.time,
                ended=last_record.time,
                working=not task_ended,
                last_level=last_record.level,
                last_message=last_message,
                text=log.text,
            )
            # The logger of an agent has the agent's name.
            agent_task_logs = task_logs_of_agents.setdefault(log.name, [])
            agent_task_logs.append(loaded_log)

        agents = []
        for name, agent_task_logs in task_logs_of_agents.items():
            agent_task_logs.sort(key=lambda loaded_log: loaded_log.started)
            agent = AgentLog(name=name, task_logs=agent_task_logs)
            agents.append(agent)
        agents.sort(key=lambda agent: agent.task_logs[0].started)
        state = cls(agents)
        return state
