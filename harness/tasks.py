import ast
import dataclasses
import enum
import re
from typing import Iterator


GOAL_ID = "goal"


class TaskStatus(enum.Enum):
    NEW = "new"
    OPEN = "open"
    CLOSED = "closed"
    FAILED = "failed"


@dataclasses.dataclass
class Task:
    id: str
    description: str
    assignee: str
    parent_id: str
    prerequisites: list[str]
    expected_outcomes: list[str]
    status: TaskStatus = TaskStatus.NEW
    # A part is a task of its own, so a task's text and its equality leave its parts out.
    children: list['Task'] = dataclasses.field(default_factory=list, repr=False, compare=False)

    @property
    def is_finished(self) -> bool:
        return self.status in (TaskStatus.CLOSED, TaskStatus.FAILED)

    def walk(self) -> Iterator['Task']:
        """This task and every task under it, depth first, each followed by its parts."""
        yield self
        for child in self.children:
            yield from child.walk()

    def find(self, task_id: str) -> 'Task | None':
        """This task or the task under it with the id; None if there is none."""
        for task in self.walk():
            if task.id == task_id:
                return task
        return None

    def serialize(self) -> str:
        """This task's text followed by the texts of its parts."""
        own_text = (
            f"id: {self.id}; parent: {self.parent_id}; assignee: {self.assignee}; "
            f"status: {self.status.value}; description: {self.description}"
            f"; prerequisites: {self.prerequisites}; expected_outcomes: {self.expected_outcomes}"
        )
        part_texts = [child.serialize() for child in self.children]
        task_texts = [own_text, *part_texts]
        tasks_text = "\n\n".join(task_texts)
        return tasks_text

    @classmethod
    def deserialize(cls, tasks_text: str) -> 'Task':
        """Makes the task that serialize wrote, with its parts."""
        # A task's text starts a line with its id; its description can hold empty lines.
        own_text, *part_texts = re.split(r"\n\n(?=id: [^;]+; parent: )", tasks_text)
        task = cls._deserialize_own(own_text)
        for part_text in part_texts:
            part = cls._deserialize_own(part_text)
            # serialize writes each part after the task it is a part of.
            parent_task = task.find(part.parent_id)
            if parent_task is None:
                raise ValueError(f"task {part.id} comes before task {part.parent_id}, which it is a part of")
            parent_task.children.append(part)
        return task

    @classmethod
    def _deserialize_own(cls, tasks_text: str) -> 'Task':
        task_format = (
            r"id: ([^;]+); parent: ([^;]*); assignee: ([^;]+); status: ([^;]+); description: (.*)"
            r"; prerequisites: (\[.*\]); expected_outcomes: (\[.*\])"
        )
        fields = re.fullmatch(task_format, tasks_text, flags=re.DOTALL)
        if fields is None:
            raise ValueError(f"this is not a task that serialize wrote: {tasks_text}")
        task_id, parent_id, assignee, status_text, description, prerequisites_text, outcomes_text = fields.groups()
        # serialize writes the lists as Python writes them.
        prerequisites = ast.literal_eval(prerequisites_text)
        expected_outcomes = ast.literal_eval(outcomes_text)
        status = TaskStatus(status_text)
        task = cls(
            id=task_id,
            description=description,
            assignee=assignee,
            parent_id=parent_id,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
            status=status,
        )
        return task
