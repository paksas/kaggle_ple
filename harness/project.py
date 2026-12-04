NO_TASKS = "(no open tasks)"


class Project:

    def __init__(self, goal: str, roles: list[str]) -> None:
        self._goal = goal
        self._roles = roles
        self._tasks: list[tuple[str, str]] = []  # (role, description), oldest first
        self._notes: list[str] = []
        self._finished = False
        self._summary = ""

    @property
    def goal(self) -> str:
        return self._goal

    async def append_note(self, note: str) -> str:
        """Add a note to the end of the scratchpad, the memory all agents share.

        Args:
            note: the text to add
        """
        self._notes.append(note)
        return "noted"

    async def scratchpad(self) -> str:
        """Read the scratchpad: the notes added so far, oldest first."""
        text = "\n\n".join(self._notes)
        return text

    async def add_task(self, role: str, description: str) -> str:
        """Add a task to the end of the task list and return the open tasks.

        Args:
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
        """
        if role not in self._roles:
            known_roles = ", ".join(self._roles)
            return f"error: no agent has the role {role}; the roles are: {known_roles}"
        task = (role, description)
        self._tasks.append(task)
        open_tasks = self.open_tasks()
        return open_tasks

    async def del_task(self, index: int) -> str:
        """Remove a task from the task list and return the open tasks.

        Args:
            index: the task's number in the task list
        """
        task_count = len(self._tasks)
        task_numbers = range(task_count)
        if index not in task_numbers:
            return f"error: there is no task {index}"
        self._tasks.pop(index)
        open_tasks = self.open_tasks()
        return open_tasks

    async def finish(self, summary: str) -> str:
        """Declare the goal reached. This closes every open task and ends the work for all agents.

        Args:
            summary: the final message: each deliverable, where it is, and the key results
        """
        self._finished = True
        self._summary = summary
        self._tasks.clear()
        return "the project is finished"

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def summary(self) -> str:
        """The summary the project was finished with; empty until then."""
        return self._summary

    def open_tasks(self) -> str:
        """The task list as text, one numbered task per line with its role."""
        if not self._tasks:
            return NO_TASKS
        lines = []
        for index, (role, description) in enumerate(self._tasks):
            lines.append(f"{index}. [{role}] {description}")
        text = "\n".join(lines)
        return text

    def has_tasks(self) -> bool:
        task_count = len(self._tasks)
        return task_count > 0

    def has_task(self, role: str) -> bool:
        """Whether a task addressed to the role is open."""
        addressed_roles = [task_role for task_role, _ in self._tasks]
        return role in addressed_roles

    def take_task(self, role: str) -> str:
        """Removes the oldest task addressed to the role from the list and returns its description."""
        addressed_roles = [task_role for task_role, _ in self._tasks]
        index = addressed_roles.index(role)
        _, description = self._tasks.pop(index)
        return description
