import dataclasses
import enum
import re
import shutil
from typing import Self
import uuid

from harness import logger


# A name without folders, so a saved file cannot land outside the project's folder.
FILE_NAME = r"\w[\w .-]*"

GOAL_ID = "goal"


class TaskStatus(enum.Enum):
    NEW = "new"
    OPEN = "open"
    CLOSED = "closed"


@dataclasses.dataclass
class Task:
    id: str
    description: str
    assignee: str
    parent_id: str
    status: TaskStatus = TaskStatus.NEW

    def __repr__(self) -> str:
        return (
            f"id: {self.id}; parent: {self.parent_id}; assignee: {self.assignee}; "
            f"status: {self.status.value}; description: {self.description}"
        )


class Project:

    def __init__(self, goal: str, roles: list[str]) -> None:
        self._goal = goal
        self._roles = roles
        self._tasks: list[Task] = []
        self._notes: list[str] = []
        self._summary: str | None = None
        self.iteration_index = 0
        self._files: dict[str, str] = {}

    @property
    def goal(self) -> str:
        return self._goal

    @property
    def files(self) -> dict[str, str]:
        """The files created by the harness."""
        return self._files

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
        """Read the task list: all tasks, oldest first, each with its id and status."""
        tasks = list(self._tasks)
        return tasks

    async def add_task(self, role: str, description: str, parent_id: str = GOAL_ID) -> None:
        """Add a task to the end of the task list.

        Args:
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
            parent_id: the id of the task this one is a part of, or goal for a part of the goal itself
        """
        if role not in self._roles:
            known_roles = ", ".join(self._roles)
            raise KeyError(f"error: no agent has the role {role}; the roles are: {known_roles}")
        task_ids = [task.id for task in self._tasks]
        if parent_id != GOAL_ID and parent_id not in task_ids:
            raise LookupError(f"there is no task {parent_id}")
        task = Task(id=str(uuid.uuid4()), description=description, assignee=role, parent_id=parent_id)
        self._tasks.append(task)

    async def close_task(self, task_id: str) -> None:
        """Close a task: nobody takes it any more, and it stays in the task list.

        Args:
            task_id: the task's id
        """
        for task in self._tasks:
            if task.id == task_id:
                task.status = TaskStatus.CLOSED
                return
        raise LookupError(f"there is no task {task_id}")

    async def open_file(self, name: str, mode: str, content: str = "") -> str:
        """Open a file of the project, to read or to write it. The task container does not have these files.

        Args:
            name: the file's name, without folders
            mode: r to read the file, w to write it
            content: the text to write; it replaces the text the file had
        """
        valid_name = re.fullmatch(FILE_NAME, name)
        if valid_name is None:
            raise ValueError(f"{name} is not a file name; use letters, digits, spaces and . _ -")
        if mode == "w":
            self._files[name] = content
            return f"wrote {name}"
        if mode != "r":
            raise ValueError(f"the mode is r or w, not {mode}")
        if name not in self._files:
            known_names = ", ".join(self._files)
            raise LookupError(f"there is no file {name}; the files are: {known_names}")
        return self._files[name]

    async def del_file(self, name: str) -> None:
        """Delete a file of the project.

        Args:
            name: the file's name
        """
        if name not in self._files:
            raise LookupError(f"there is no file {name}")
        del self._files[name]

    async def finish(self, summary: str) -> None:
        """Declare the goal reached. 

        Args:
            summary: the final message: each deliverable, where it is, and the key results
        """
        self._summary = summary
        for task in self._tasks:
            task.status = TaskStatus.CLOSED

    @property
    def finished(self) -> bool:
        return self._summary is not None

    @property
    def summary(self) -> str | None:
        """The summary the project was finished with; empty until then."""
        return self._summary

    def serialize(self, folder_name: str) -> None:
        """Saves the project in the log folder; does nothing without one."""
        log_dir = logger.root_dir()
        if log_dir is None:
            return
        folder = log_dir / folder_name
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

        summary_path = folder / "summary.txt"
        summary_path.unlink(missing_ok=True)
        if self._summary is not None:
            summary_path.write_text(self._summary)

        iteration_path = folder / "iteration.txt"
        iteration_path.write_text(f"{self.iteration_index}")

        files_folder = folder / "files"
        shutil.rmtree(files_folder, ignore_errors=True)
        files_folder.mkdir(exist_ok=True)
        for name, content in self._files.items():
            file_path = files_folder / name
            file_path.write_text(content)

    @classmethod
    def deserialize(cls, folder_name: str, roles: list[str]) -> Self:
        """Makes the project that serialize wrote into the folder; its roles are not written there."""
        log_dir = logger.root_dir()
        assert log_dir is not None
        folder = log_dir / folder_name
        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        project = cls(goal=goal, roles=roles)

        iteration_path = folder / "iteration.txt"
        iteration_text = iteration_path.read_text()
        project.iteration_index = int(iteration_text)

        tasks_path = folder / "tasks.txt"
        tasks_text = tasks_path.read_text()
        task_start = r"^id: ([^;]+); parent: ([^;]+); assignee: ([^;]+); status: ([^;]+); description: "
        pieces = re.split(task_start, tasks_text, flags=re.MULTILINE)
        task_ids = pieces[1::5]
        parent_ids = pieces[2::5]
        assignees = pieces[3::5]
        status_texts = pieces[4::5]
        descriptions = pieces[5::5]
        written_tasks = zip(task_ids, parent_ids, assignees, status_texts, descriptions)
        for task_id, parent_id, assignee, status_text, description_text in written_tasks:
            description = description_text.removesuffix("\n\n")
            status = TaskStatus(status_text)
            # The work on an open task was interrupted, so it starts over.
            if status == TaskStatus.OPEN:
                status = TaskStatus.NEW
            task = Task(
                id=task_id, description=description, assignee=assignee, parent_id=parent_id, status=status
            )
            project._tasks.append(task)
        # The iteration that worked on the open tasks was interrupted, so it starts over.
        was_interrupted = TaskStatus.OPEN.value in status_texts
        if was_interrupted:
            project.iteration_index -= 1

        scratchpad_path = folder / "scratchpad.txt"
        scratchpad = scratchpad_path.read_text()
        if scratchpad:
            project._notes.append(scratchpad)

        summary_path = folder / "summary.txt"
        if summary_path.exists():
            summary = summary_path.read_text()
            project._summary = summary

        files_folder = folder / "files"
        # The Finder adds hidden files of its own.
        for file_path in files_folder.glob("[!.]*"):
            project._files[file_path.name] = file_path.read_text()
        return project

    def has_tasks(self) -> bool:
        task_count = len(self._tasks)
        return task_count > 0

    def try_take_task(self, role: str) -> Task | None:
        """Opens the oldest new task addressed to the role and returns it; None if there is none."""
        for task in self._tasks:
            if task.assignee == role and task.status == TaskStatus.NEW:
                task.status = TaskStatus.OPEN
                return task
        return None
