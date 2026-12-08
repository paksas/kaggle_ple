import dataclasses
import pathlib
import re
from typing import Self
import uuid


@dataclasses.dataclass
class Task:
    id: str
    description: str
    assignee: str

    def __repr__(self) -> str:
        return f"id: {self.id}; assignee: {self.assignee}; description: {self.description}"


class Project:

    def __init__(self, goal: str, roles: list[str]) -> None:
        self._goal = goal
        self._roles = roles
        self._tasks: list[Task] = []
        self._notes: list[str] = []
        self._summary: str | None = None

    @property
    def goal(self) -> str:
        return self._goal

    async def append_note(self, note: str) -> None:
        """Add a note to the end of the scratchpad, the memory all agents share.

        Args:
            note: the text to add
        """
        self._notes.append(note)

    async def scratchpad(self) -> str:
        """Read the scratchpad: the notes added so far, oldest first."""
        text = "\n\n".join(self._notes)
        return text

    async def tasks(self) -> list[Task]:
        """Read the task list: the tasks nobody has taken yet, oldest first, each with its id."""
        tasks = list(self._tasks)
        return tasks

    async def add_task(self, role: str, description: str) -> None:
        """Add a task to the end of the task list.

        Args:
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
        """
        if role not in self._roles:
            known_roles = ", ".join(self._roles)
            raise KeyError(f"error: no agent has the role {role}; the roles are: {known_roles}")
        task = Task(id=str(uuid.uuid4()), description=description, assignee=role)
        self._tasks.append(task)

    async def del_task(self, task_id: str) -> None:
        """Remove a task from the task list.

        Args:
            task_id: the task's id
        """
        task_ids = [task.id for task in self._tasks]
        if task_id not in task_ids:
            raise LookupError(f"there is no task {task_id}")
        index = task_ids.index(task_id)
        self._tasks.pop(index)

    async def finish(self, summary: str) -> None:
        """Declare the goal reached. 

        Args:
            summary: the final message: each deliverable, where it is, and the key results
        """
        self._summary = summary
        self._tasks.clear()

    @property
    def finished(self) -> bool:
        return self._summary is not None

    @property
    def summary(self) -> str | None:
        """The summary the project was finished with; empty until then."""
        return self._summary

    def serialize(self, folder: pathlib.Path) -> None:
        """Writes the goal, the tasks, the scratchpad and the summary into the folder, a file each."""
        folder.mkdir(parents=True, exist_ok=True)

        goal_path = folder / "goal.txt"
        goal_path.write_text(self._goal)

        task_texts = [repr(task) for task in self._tasks]
        tasks_text = "\n\n".join(task_texts)
        tasks_path = folder / "tasks.txt"
        tasks_path.write_text(tasks_text)

        scratchpad = "\n\n".join(self._notes)
        scratchpad_path = folder / "scratchpad.txt"
        scratchpad_path.write_text(scratchpad)

        # There is no summary before the project is finished.
        if self._summary is not None:
            summary_path = folder / "summary.txt"
            summary_path.write_text(self._summary)

    @classmethod
    def deserialize(cls, folder: pathlib.Path, roles: list[str]) -> Self:
        """Makes the project that serialize wrote into the folder; its roles are not written there."""
        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        project = cls(goal=goal, roles=roles)

        tasks_path = folder / "tasks.txt"
        tasks_text = tasks_path.read_text()
        task_start = r"^id: ([^;]+); assignee: ([^;]+); description: "
        pieces = re.split(task_start, tasks_text, flags=re.MULTILINE)
        task_ids = pieces[1::3]
        assignees = pieces[2::3]
        descriptions = pieces[3::3]
        written_tasks = zip(task_ids, assignees, descriptions)
        for task_id, assignee, description_text in written_tasks:
            description = description_text.removesuffix("\n\n")
            task = Task(id=task_id, description=description, assignee=assignee)
            project._tasks.append(task)

        scratchpad_path = folder / "scratchpad.txt"
        scratchpad = scratchpad_path.read_text()
        if scratchpad:
            project._notes.append(scratchpad)

        summary_path = folder / "summary.txt"
        if summary_path.exists():
            summary = summary_path.read_text()
            project._summary = summary
        return project

    def has_tasks(self) -> bool:
        task_count = len(self._tasks)
        return task_count > 0

    def try_take_task(self, role: str) -> Task | None:
        """Removes the oldest task addressed to the role from the list and returns it; None if there is none."""
        addressed_roles = [task.assignee for task in self._tasks]
        if role not in addressed_roles:
            return None
        index = addressed_roles.index(role)
        task = self._tasks.pop(index)
        return task
