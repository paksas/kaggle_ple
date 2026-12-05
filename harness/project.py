import dataclasses
import uuid

SERIALIZED = """\
The goal:
{goal}

Summary:
{summary}

Tasks:
{tasks}

Scratchpad:
{scratchpad}
"""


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

    def serialize(self) -> str:
        """The whole project as text, to save it to a file."""
        scratchpad = "\n\n".join(self._notes)
        serialized = SERIALIZED.format(
            goal=self._goal,
            summary=self._summary,
            tasks=self._tasks,
            scratchpad=scratchpad,
        )
        return serialized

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
